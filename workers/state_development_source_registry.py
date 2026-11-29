"""Validate and flatten the versioned state-development source registry."""

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SOURCE_REGISTRY = ROOT / "data/state-development-sources/index.json"
VERSION = "state-development-evidence/1"
STATES = [
    ("28", "Andhra Pradesh"),
    ("12", "Arunachal Pradesh"),
    ("18", "Assam"),
    ("10", "Bihar"),
    ("22", "Chhattisgarh"),
    ("30", "Goa"),
    ("24", "Gujarat"),
    ("6", "Haryana"),
    ("2", "Himachal Pradesh"),
    ("20", "Jharkhand"),
    ("29", "Karnataka"),
    ("32", "Kerala"),
    ("23", "Madhya Pradesh"),
    ("27", "Maharashtra"),
    ("14", "Manipur"),
    ("17", "Meghalaya"),
    ("15", "Mizoram"),
    ("13", "Nagaland"),
    ("21", "Odisha"),
    ("3", "Punjab"),
    ("8", "Rajasthan"),
    ("11", "Sikkim"),
    ("33", "Tamil Nadu"),
    ("36", "Telangana"),
    ("16", "Tripura"),
    ("9", "Uttar Pradesh"),
    ("5", "Uttarakhand"),
    ("19", "West Bengal"),
]


def read_json_object(path, label):
    value = json.loads(path.read_text())
    if not isinstance(value, dict):
        raise ValueError(f"{label} must be a JSON object: {path}")
    return value


def registry_path(parent, relative, label):
    if not isinstance(relative, str) or not relative or Path(relative).is_absolute():
        raise ValueError(f"{label} must be a non-empty relative path")
    parent = parent.resolve()
    candidate = (parent / relative).resolve()
    try:
        candidate.relative_to(parent)
    except ValueError as error:
        raise ValueError(f"{label} escapes its registry directory: {relative}") from error
    if candidate.suffix != ".json":
        raise ValueError(f"{label} must reference a JSON file: {relative}")
    return candidate


def validate_sources(sources, label, source_ids):
    if not isinstance(sources, list):
        raise ValueError(f"{label} sources must be an array")
    validated = []
    for source in sources:
        if not isinstance(source, dict):
            raise ValueError(f"{label} source entries must be objects")
        for key in ("id", "kind", "url"):
            if not isinstance(source.get(key), str) or not source[key]:
                raise ValueError(f"{label} source {key} must be a non-empty string")
        if source["id"] in source_ids:
            raise ValueError(f"Duplicate source id in registry: {source['id']}")
        source_ids.add(source["id"])
        validated.append(source)
    return validated


def validate_source_group_scope(scope, state_code):
    if not isinstance(scope, dict) or scope.get("type") not in (
        "statewide",
        "agency",
        "district",
    ):
        raise ValueError(f"State {state_code} source-group scope is invalid")
    if scope["type"] in ("agency", "district") and not isinstance(scope.get("name"), str):
        raise ValueError(f"State {state_code} source-group scope name is required")
    if scope["type"] == "district" and not isinstance(scope.get("areaId"), str):
        raise ValueError(f"State {state_code} district source-group areaId is required")


def validate_flat_plan(plan, label="private source plan"):
    if not isinstance(plan.get("states"), list):
        raise ValueError(f"{label} states must be an array")
    expected = {code: name for code, name in STATES}
    seen_codes = set()
    source_ids = set()
    for state in plan["states"]:
        if not isinstance(state, dict):
            raise ValueError(f"{label} state entries must be objects")
        code = state.get("code")
        if code in seen_codes:
            raise ValueError(f"Duplicate state code in registry: {code}")
        if code not in expected or state.get("name") != expected[code]:
            raise ValueError(f"Unknown or mismatched state identity: {code}")
        seen_codes.add(code)
        validate_sources(state.get("sources"), f"state {code}", source_ids)
    return plan


def load_source_registry(index_path=SOURCE_REGISTRY):
    index_path = Path(index_path)
    manifest = read_json_object(index_path, "source registry index")
    if manifest.get("version") != VERSION:
        raise ValueError("Source registry index version changed")
    if (
        not isinstance(manifest.get("financialYears"), list)
        or not manifest["financialYears"]
        or not all(isinstance(year, str) and year for year in manifest["financialYears"])
    ):
        raise ValueError("Source registry financialYears must be a non-empty string array")
    for key in ("collectionOrder", "sourceStatus"):
        if not isinstance(manifest.get(key), str) or not manifest[key]:
            raise ValueError(f"Source registry {key} must be a non-empty string")
    references = manifest.get("states")
    if not isinstance(references, list):
        raise ValueError("Source registry index states must be an array")
    states = []
    source_ids = set()
    seen_codes = set()
    observed_order = []
    expected = {code: name for code, name in STATES}
    for reference in references:
        if not isinstance(reference, dict):
            raise ValueError("Source registry state references must be objects")
        code = reference.get("code")
        name = reference.get("name")
        if code in seen_codes:
            raise ValueError(f"Duplicate state code in registry: {code}")
        if code not in expected or name != expected[code]:
            raise ValueError(f"Unknown or mismatched state identity: {code}")
        seen_codes.add(code)
        observed_order.append((code, name))
        state_path = registry_path(index_path.parent, reference.get("path"), f"state {code} path")
        state = read_json_object(state_path, f"state {code} registry")
        if state.get("version") != "state-development-state-sources/1":
            raise ValueError(f"State {code} registry version changed")
        if state.get("code") != code or state.get("name") != name:
            raise ValueError(f"State registry identity does not match index: {code}")
        if not isinstance(state.get("nextAction"), str) or not state["nextAction"]:
            raise ValueError(f"State {code} nextAction must be a non-empty string")
        sources = validate_sources(state.get("sources", []), f"state {code}", source_ids)
        source_files = state.get("sourceFiles", [])
        if (
            not isinstance(source_files, list)
            or not all(isinstance(relative, str) for relative in source_files)
            or len(source_files) != len(set(source_files))
        ):
            raise ValueError(f"State {code} sourceFiles must be a distinct array")
        for relative in source_files:
            group_path = registry_path(state_path.parent, relative, f"state {code} source file")
            group = read_json_object(group_path, f"state {code} source group")
            if group.get("version") != "state-development-source-group/1":
                raise ValueError(f"State {code} source-group version changed")
            if group.get("stateCode") != code:
                raise ValueError(f"Source-group state code does not match state {code}")
            validate_source_group_scope(group.get("scope"), code)
            sources += validate_sources(
                group.get("sources"), f"state {code} source group", source_ids
            )
        states.append(
            {
                "code": code,
                "name": name,
                "nextAction": state["nextAction"],
                "sources": sources,
            }
        )
    if seen_codes != set(expected):
        missing = ", ".join(sorted(set(expected) - seen_codes))
        raise ValueError(f"Source registry is missing state codes: {missing}")
    if observed_order != STATES:
        raise ValueError("Source registry state order changed")
    return {
        "version": manifest["version"],
        "financialYears": manifest["financialYears"],
        "collectionOrder": manifest["collectionOrder"],
        "sourceStatus": manifest["sourceStatus"],
        "states": states,
    }


def main():
    plan = load_source_registry()
    print(
        json.dumps(
            {
                "valid": True,
                "states": len(plan["states"]),
                "sources": sum(len(state["sources"]) for state in plan["states"]),
            }
        )
    )


if __name__ == "__main__":
    main()
