# State development source registry

`index.json` contains the global collection settings and the ordered list of state files. Each state file owns its source inventory and next action. Large inventories may use ordered `sourceFiles`; the collector appends those groups in the listed order and presents the same flat state/source contract to acquisition code.

Telangana demonstrates the grouped layout:

```text
states/36-telangana/
├── state.json
├── statewide-budget.json
├── statewide-portals.json
├── agencies/hmda.json
└── districts/
    ├── hyderabad.json
    ├── medchal-malkajgiri.json
    └── rangareddy.json
```

Add ordinary sources to the relevant state file. Create a source group only when it gives contributors a concrete ownership boundary, such as a district or agency. Preserve the ordering of existing sources unless collection order is intentionally changing.

Source IDs are globally unique and stable. Do not replace an older documentary edition in place: add the new edition with its own identity and preserve hashes, publication dates, handling limits and uncertainty. Git records revisions to registry files; copied `v1.json` or `v2.json` snapshots are not used.

The loader rejects missing states, reordered state references, duplicate source IDs, mismatched state/group identities and paths that escape their registry directory. Private acquisition may still provide the ignored flat `data/acquisition/state-development/plan.json` override.

Validate the checked-in hierarchy without collecting any sources:

```sh
python workers/state_development_source_registry.py
```
