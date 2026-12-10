from state_development_programme_tables import (
    ap_programmes,
    assam_current_heads,
    hp_current_heads,
    cg_afs_heads,
    maharashtra_targeted_programmes,
    manipur_current_heads,
    haryana_programmes,
    karnataka_regional_programmes,
    tamil_inspected_revenue_heads,
    goa_current_heads,
    goa_demand_major_heads,
    jharkhand_crossreferenced_june_actuals,
    goa_demand_budget_summaries,
    sikkim_sic_budget_heads,
)
from state_development_inspected_accounts import inspected_accounts

"""Source-specific candidates from preserved originals; no approvals/public totals."""
import json
import re
from datetime import datetime
import calendar
import hashlib
from decimal import Decimal
from pathlib import Path
from state_development_collection import ROOT, BASE, write, now, STATES
from state_development_amounts import rupees, reference
from state_development_budget_tables import additional_budget_records
from state_development_remaining_tables import remaining_budget_records


def contractor_name(value):
    name = " ".join((value or "").split())
    return (
        None
        if name.lower() in ("", "-", "--", "na", "n/a", "nil", "not awarded", "not applicable")
        else name
    )


def ap_budget(doc, extraction):
    facts = []
    for page, groups in [
        (14, [("2025-2026", "original", 3)]),
        (15, [("2025-2026", "revised", 0), ("2026-2027", "original", 3)]),
    ]:
        lines = extraction["pages"][page - 1]["lines"]
        headings = " ".join(r["text"] for r in lines[:5])
        if "Sector-wise allocation" not in headings or "Crore" not in headings:
            raise ValueError("AP table header changed")
        for row in lines:
            m = re.match(
                r"^\s*(\d{1,2})\s+(.+?)\s{2,}(-?[\d,]+\.\d{2}(?:\s+-?[\d,]+\.\d{2}){5})\s*$",
                row["text"],
            )
            if not m:
                continue
            number = int(m[1])
            values = m[3].split()
            for fy, edition, start in groups:
                rev, cap, total = values[start : start + 3]
                difference = (
                    Decimal(total.replace(",", ""))
                    - Decimal(rev.replace(",", ""))
                    - Decimal(cap.replace(",", ""))
                )
                facts.append(
                    {
                        "id": f"{doc['sha256']}:p{page}:sector{number}:{fy}:{edition}",
                        "stateCode": "28",
                        "financialYear": fy,
                        "purposeLabel": m[2].strip(),
                        "measure": "allocated",
                        "estimate": edition,
                        "unit": "crore",
                        "sourceRevenue": rev,
                        "sourceCapital": cap,
                        "sourceTotal": total,
                        "amountRupees": rupees(total, "crore"),
                        "revenueRupees": rupees(rev, "crore"),
                        "capitalRupees": rupees(cap, "crore"),
                        "printedArithmeticDifferenceCrore": str(difference),
                        "classification": "mixed_or_unresolved"
                        if number != 21
                        else "general_services_context",
                        "aggregation": "sector_total",
                        "origin": "state_budget_including_transfers",
                        "reviewStatus": "awaiting_review",
                        "source": reference(
                            doc,
                            f"PDF page {page}, printed page {page - 5}, sector row {number}; {edition} estimate {fy}, Revenue/Capital/Total columns",
                        ),
                        "notes": "Sector allocation includes operating expenditure and transfers. Maintenance split and development-only classification require detailed heads. Revenue plus capital must not be added again to the total. Not actual spending or a project payment.",
                    }
                )
    if len(facts) != 63:
        raise ValueError(
            "Expected 21 source sectors in each of three requested year/edition columns"
        )
    return facts


def source_projects(doc, extraction):
    rows = []
    notice_header = ["Tender Title", "Reference No", "Closing Date", "Bid Opening Date"]
    has_notice_header = any(t["rows"][0] == notice_header for t in extraction["tables"])
    for table in extraction["tables"]:
        header = table["rows"][0]
        notice_rows = table["rows"][1:]
        # NIC puts the labelled header in a parent table and the live rows in
        # an inner activeTenders table. Accept that explicit four-column layout.
        if (
            has_notice_header
            and len(header) == 4
            and re.match(r"^\d+\.\s", header[0])
            and re.match(r"^\d{2}-[A-Za-z]{3}-202[56]", header[2])
        ):
            header = notice_header
            notice_rows = table["rows"]
        if "Tender Title" in header and "Reference No" in header and "Closing Date" in header:
            columns = {v: i for i, v in enumerate(header)}
            for n, row in enumerate(notice_rows, 1):
                if len(row) != len(header):
                    continue
                rows.append(
                    {
                        "id": f"{doc['sha256']}:t{table['table']}:r{n}",
                        "stateCode": doc["stateCode"],
                        "sourceProjectId": row[columns["Reference No"]],
                        "projectIdBasis": "official_tender_reference",
                        "title": row[columns["Tender Title"]],
                        "contractorName": None,
                        "stage": "tender_notice",
                        "financialYear": None,
                        "awardDate": None,
                        "contractAmountRupees": None,
                        "paymentAmountRupees": None,
                        "sourceClosingDate": row[columns["Closing Date"]],
                        "location": None,
                        "reviewStatus": "awaiting_review",
                        "source": reference(
                            doc, f"HTML public tender table {table['table']}, row {n}"
                        ),
                        "notes": "Visible latest-notice sample only, not the full state tender register. Closing/opening dates are not award or payment dates. Year, estimate, winning bidder and exact geography require the original tender/award.",
                    }
                )
        if "Successful Bidder" in header:
            for n, row in enumerate(table["rows"][1:], 1):
                if len(row) != 4 or not row[1].isdigit():
                    continue
                rows.append(
                    {
                        "id": f"{doc['sha256']}:t{table['table']}:r{n}",
                        "stateCode": doc["stateCode"],
                        "sourceProjectId": row[1],
                        "projectIdBasis": "official_tender_id",
                        "title": row[2],
                        "contractorName": row[3],
                        "stage": "award_reported",
                        "financialYear": None,
                        "awardDate": None,
                        "contractAmountRupees": None,
                        "paymentAmountRupees": None,
                        "location": None,
                        "reviewStatus": "awaiting_review",
                        "source": reference(
                            doc, f"HTML table {table['table']}, row {n}, Tender ID {row[1]}"
                        ),
                        "notes": "Source names a successful bidder but supplies no award date/value. Do not assign to the requested two-year window until dated evidence is found.",
                    }
                )
        if "TPC (Rs. in Cr)" in header and "Name of the Contractor" in header:
            columns = {v: i for i, v in enumerate(header)}
            for n, row in enumerate(table["rows"][1:], 1):
                if len(row) != len(header):
                    continue

                def field(k):
                    return row[columns[k]].strip()

                cost = field("TPC (Rs. in Cr)")
                rows.append(
                    {
                        "id": f"{doc['sha256']}:t{table['table']}:r{n}",
                        "stateCode": doc["stateCode"],
                        "sourceProjectId": None,
                        "projectIdBasis": "source_row_only",
                        "title": field("Name of Project"),
                        "contractorName": field("Name of the Contractor") or None,
                        "stage": field("Project Status"),
                        "projectCostRupees": rupees(cost, "crore"),
                        "sourceCost": cost,
                        "costBasis": "total_project_cost",
                        "awardDateSource": field("Date of Award") or None,
                        "financialYear": None,
                        "periodEnd": None,
                        "physicalProgressSource": field(
                            "Cumulative Physical progress ( %) as Per PMIS"
                        ),
                        "financialProgressSource": field(
                            "Cumulative Financial progress (%) as Per PMIS"
                        ),
                        "paymentAmountRupees": None,
                        "location": None,
                        "reviewStatus": "awaiting_review",
                        "source": reference(doc, f"HTML table {table['table']}, source row {n}"),
                        "notes": "Agency-reported project cost and progress. Financial progress percentage is not converted into paid money. Prior-year awarded projects may be active now, but yearly spending is unavailable. Exact project identifier/alignment and reporting cutoff require further originals.",
                    }
                )
    return rows


def monthly_accounts(doc, extraction):
    if not extraction["pages"]:
        return []
    lines = extraction["pages"][0]["lines"]
    heading = " ".join(r["text"] for r in lines[:25])
    # This adapter accepts the explicit CAG overview layout only. Other layouts
    # stay in the preserved original rather than being guessed into totals.
    if not re.search(r"accounts\s+at\s+a\s+glance", heading, re.I) or not re.search(
        r"in\s+crores?", heading, re.I
    ):
        return []
    date_match = re.search(
        r"(?:end\s+of|month\s+of)\s+([A-Za-z]+)(?:\s*\([A-Za-z]+\))?[\s,-]+(202[56])", heading, re.I
    )
    period_basis = "explicit_report_month_and_calendar_year"
    if date_match:
        try:
            month = datetime.strptime(date_match[1][:3], "%b").month
        except ValueError:
            return []
        year = int(date_match[2])
        month_label = date_match[1]
    else:
        numeric_month = re.search(r"end\s+of\s+(\d{1,2})\s*,\s*(202[56])", heading, re.I)
        if numeric_month:
            month = int(numeric_month[1])
            year = int(numeric_month[2])
            month_label = calendar.month_name[month] if 1 <= month <= 12 else ""
            if not month_label:
                return []
        else:
            # Sikkim/Odisha place the fiscal year and named month in separate
            # header cells. A single explicit fiscal scope plus its month
            # establishes the calendar year without using the file name.
            fiscal = set(re.findall(r"\b(202[56])\s*-\s*(?:20)?(2[67])\b", heading))
            named = re.search(r"(?:end\s+of|Actuals\s+up\s+to)\s+([A-Za-z]+)", heading, re.I)
            if not named:
                named = re.search(
                    r"\b(January|February|March|April|May|June|July|August|September|October|November|December)\s*\((?:Pre|P|S|Sy|Sup)\)",
                    heading,
                    re.I,
                )
            if len(fiscal) != 1 or not named:
                return []
            start, end = next(iter(fiscal))
            if int(end) != int(start) % 100 + 1:
                return []
            try:
                month = datetime.strptime(named[1][:3], "%b").month
            except ValueError:
                return []
            year = int(start) + (month < 4)
            month_label = named[1]
            period_basis = "report_month_with_explicit_fiscal_scope"
    cutoff = f"{year:04}-{month:02}-{calendar.monthrange(year, month)[1]:02}"
    fy = f"{year if month >= 4 else year - 1}-{year + 1 if month >= 4 else year}"
    if fy not in ["2025-2026", "2026-2027"]:
        return []
    facts = []
    for row in lines:
        m = re.match(
            r"^\s*(?:\(?\d+[.)]?|\(?[a-zivx]+\))\s+(Revenue Expenditure|Capital Expenditure|Total Expenditure|Loans and Advances Disbursed|Sector[- ]wise Expenditure|General Sector|Social Sector|Economic Sector)\b",
            row["text"],
            re.I,
        )
        if not m:
            continue
        values = re.findall(r"-?\d[\d,]*\.\d+", row["text"])
        if len(values) != 4:
            continue
        budget, actual, percent, previous = values
        # Percentage columns check the field ordering; disagreement is retained
        # but does not turn an uncertain layout into a normalized fact.
        b = Decimal(budget.replace(",", ""))
        a = Decimal(actual.replace(",", ""))
        reported = Decimal(percent.replace(",", ""))
        if b and abs(a / b * 100 - reported) > Decimal(".10"):
            continue
        facts.append(
            {
                "id": f"{doc['sha256']}:p1:l{row['line']}",
                "stateCode": doc["stateCode"],
                "financialYear": fy,
                "purposeLabel": m[1],
                "measure": "reported_spent",
                "estimate": "not_applicable",
                "unit": "crore",
                "sourceBudget": budget,
                "sourceActual": actual,
                "amountRupees": rupees(actual, "crore"),
                "periodStart": fy[:4] + "-04-01",
                "periodEnd": cutoff,
                "periodBasis": period_basis,
                "classification": "broad_financial_context",
                "aggregation": "overview_parent",
                "reviewStatus": "awaiting_review",
                "source": reference(
                    doc,
                    f"PDF page 1, line {row['line']}; Actuals up to {month_label} {year}; source crore",
                ),
                "notes": "Source-reported booked expenditure in the CAG monthly overview. Broad expenditure, not a development-only total or individual payment. Revenue/capital, total and sector rows overlap; treat them as breakdowns, not additive payments. Monthly snapshots overlap; do not sum cumulative figures. Annual finalisation and scope/recovery definitions remain separate.",
            }
        )
    return facts


def hmda_financial_expenditure(doc, extraction):
    """Selected HMDA booked-accounting lines; never infer cash payment or project allocation."""
    editions = {
        "hmda-audited-financials-2025-26": {
            "sha256": "bcded48b1acb30d2e22e61d4c5e68df9630ec430c594e653890e443795633545",
            "financialYear": "2025-2026",
            "periodStart": "2025-04-01",
            "periodEnd": "2026-03-31",
            "capitalPage": 11,
            "expensePage": 12,
            "capitalPeriodLabel": "2026 (Audited)",
            "expensePeriodLabel": "FY 2025-26",
            "reportStatus": "audited",
            "periodBasis": "audited_financial_year",
        },
        "hmda-q1-financials-2026-27": {
            "sha256": "24e672cb064a862032d5b6a5003af6abb1560ff38559863399f7e1226300915f",
            "financialYear": "2026-2027",
            "periodStart": "2026-04-01",
            "periodEnd": "2026-06-30",
            "capitalPage": 10,
            "expensePage": 11,
            "capitalPeriodLabel": "FY 2026-27",
            "expensePeriodLabel": "FY 2026-27",
            "reportStatus": "unaudited_limited_review",
            "periodBasis": "quarter_to_date_interim_accounts",
        },
    }
    edition = editions.get(doc["sourceId"])
    if not edition:
        return []
    if doc["stateCode"] != "36" or doc["sha256"] != edition["sha256"]:
        raise ValueError("HMDA financial source edition changed")

    pages = {page["page"]: page["lines"] for page in extraction["pages"]}
    capital_lines = pages.get(edition["capitalPage"])
    expense_lines = pages.get(edition["expensePage"])
    if not capital_lines or not expense_lines:
        raise ValueError("HMDA financial statement pages unavailable")
    capital_header = " ".join(row["text"] for row in capital_lines[:12])
    expense_header = " ".join(row["text"] for row in expense_lines[:60])
    if not all(
        token in capital_header
        for token in ("Capital Work in Progress", "All amounts in lakhs in Indian Rupees")
    ):
        raise ValueError("HMDA capital-work schedule header changed")
    if not all(
        token in expense_header
        for token in ("Other Expenses", "All amounts in lakhs in Indian Rupees")
    ):
        raise ValueError("HMDA expense schedule header changed")
    if edition["capitalPeriodLabel"] not in capital_header:
        raise ValueError("HMDA capital-period column changed")
    if edition["expensePeriodLabel"] not in expense_header:
        raise ValueError("HMDA expense-period column changed")

    selected = [
        (
            capital_lines,
            "Add: Additions during the year",
            "Capital Work in Progress additions",
            "capital_work_in_progress_additions",
            "infrastructure",
        ),
        (
            expense_lines,
            "(i) Buildings",
            "Maintenance — Buildings",
            "maintenance_expense",
            "infrastructure",
        ),
        (
            expense_lines,
            "(iii) Parks,Flyovers and Lakes",
            "Maintenance — Parks, Flyovers and Lakes",
            "maintenance_expense",
            "infrastructure",
        ),
        (
            expense_lines,
            "(v) Urban Blocks",
            "Maintenance — Urban Blocks",
            "maintenance_expense",
            "other",
        ),
    ]
    result = []
    for lines, source_label, purpose, classification, purpose_code in selected:
        matches = [row for row in lines if source_label in " ".join(row["text"].split())]
        if len(matches) != 1:
            raise ValueError(f"HMDA financial row changed: {source_label}")
        values = re.findall(r"-?\d[\d,]*\.\d{2}", matches[0]["text"])
        if len(values) != 2:
            raise ValueError(f"HMDA comparative columns changed: {source_label}")
        source_actual = values[0]
        page_number = edition["capitalPage"] if lines is capital_lines else edition["expensePage"]
        record_key = re.sub(r"[^a-z0-9]+", "_", purpose.lower()).strip("_")
        result.append(
            {
                "id": f"{doc['sha256']}:p{page_number}:l{matches[0]['line']}:{record_key}",
                "stateCode": "36",
                "financialYear": edition["financialYear"],
                "purposeLabel": purpose,
                "purposeCode": purpose_code,
                "measure": "reported_spent",
                "estimate": "not_applicable",
                "accountingBasis": "booked_expenditure",
                "unit": "lakh",
                "sourceActual": source_actual,
                "amountRupees": rupees(source_actual, "lakh"),
                "periodStart": edition["periodStart"],
                "periodEnd": edition["periodEnd"],
                "periodBasis": edition["periodBasis"],
                "reportStatus": edition["reportStatus"],
                "aggregation": "hmda_financial_statement_line",
                "classification": classification,
                "origin": "local_metropolitan_authority_accounts",
                "sourceAgency": "Hyderabad Metropolitan Development Authority",
                "sourceGeographyLabel": "Hyderabad Metropolitan Region",
                "geographicPrecision": "agency_jurisdiction_not_project_location",
                "reviewStatus": "awaiting_review",
                "publicationApproved": False,
                "source": reference(
                    doc,
                    f"Original PDF page {page_number}, line {matches[0]['line']}, {source_label}; {edition['financialYear']} current-period column; source unit lakh",
                ),
                "notes": (
                    "Balance-sheet schedule addition to capital work in progress: a booked capital cost movement, not the closing balance, a cash payment, or an amount allocated to an identified project. It must not be assumed disjoint from income-statement expenses without review."
                    if classification == "capital_work_in_progress_additions"
                    else "Income-statement maintenance expense recorded by HMDA. Maintenance is retained separately from capital development, and this agency-level line is not an individual work, contract, bill, cash payment, or proof of completion."
                ),
            }
        )
    if len(result) != 4:
        raise ValueError("HMDA selected financial row count changed")
    return result


def hyderabad_district_land_acquisition_projects(doc, extraction):
    """Project identity from District Collector notices; no financial stage is inferred."""
    editions = {
        "hyderabad-district-gandhi-sarovar-land-acquisition-2026": {
            "sha256": "cb9e669c3ee6eecfe24e0e6e00f0d2282c0a5eb78baa403c8696f9e1236bfe2b",
            "titleToken": "Gandhi Sarovar Project as a Part of Musi Riverfront Development Project",
            "descriptionTokens": [
                "Musi Riverfront Development Corporation Limited (MRDCL)",
                "Ac 0.30 Gts.",
                "Langer House and Quila Mohd Nagar Villages",
                "Golconda Mandal",
            ],
            "noticeDate": "13/08/2026",
            "stage": "preliminary_land_acquisition_notification",
            "officialIds": ["MRDCL Gandhi Sarovar Project", "Form VI 13-08-2026"],
            "projectTitle": "Gandhi Sarovar Project as part of the Musi Riverfront Development Project",
            "implementingAgency": "Musi Riverfront Development Corporation Limited",
            "mandals": ["Golconda"],
            "villages": ["Langer House", "Quila Mohd Nagar"],
            "sourceDocumentCount": 1,
        },
        "hyderabad-district-sh01-land-acquisition-2026": {
            "sha256": "eb91dfc7f76d08c37c7d204fe2246a9221bd3c63127dfbf131557fc936cf4bac",
            "titleToken": "Elevated Corridor from Paradise Junction to Shamirpet at ORR Junction",
            "descriptionTokens": [
                "SH-01",
                "Thokatta",
                "Kakaguda",
                "Tirumalgherry",
                "Machabollaram",
            ],
            "noticeDate": "04/08/2026",
            "stage": "land_acquisition_public_declaration",
            "officialIds": ["SH-01", "Public Declarations 30-37"],
            "projectTitle": "Elevated Corridor from Paradise Junction to Shameerpet at ORR Junction on SH-01",
            "implementingAgency": None,
            "mandals": ["Tirumalgherry"],
            "villages": ["Thokatta", "Kakaguda", "Tirumalgherry", "Machabollaram"],
            "sourceDocumentCount": 8,
        },
        "hyderabad-district-nh44-land-acquisition-2026": {
            "sha256": "c6849788f9870a3fe5b26f0192c57b4231fc7a0d6eca11225498867c85411551",
            "titleToken": "Elevated Corridor from Paradise Junction to Bowenpally Dairy Farm Road",
            "descriptionTokens": ["NH-44", "Gazette No.2,3,4,5,6,7"],
            "noticeDate": "20/05/2026",
            "stage": "land_acquisition_public_declaration",
            "officialIds": ["NH-44", "Gazette Nos. 2-7"],
            "projectTitle": "Elevated Corridor from Paradise Junction to Bowenpally Dairy Farm Road on NH-44",
            "implementingAgency": None,
            "mandals": ["Tirumalgherry", "Secunderabad"],
            "villages": ["Thokatta", "Bowenpally", "Seetharampur", "Bholakpur"],
            "sourceDocumentCount": 6,
        },
    }
    edition = editions.get(doc["sourceId"])
    if not edition:
        return []
    if doc["stateCode"] != "36" or doc["sha256"] != edition["sha256"]:
        raise ValueError("Hyderabad District project-notice source edition changed")
    tables = extraction.get("tables", [])
    notice_tables = [
        table
        for table in tables
        if table.get("rows")
        and table["rows"][0] == ["Title", "Description", "Start Date", "End Date", "File"]
    ]
    if len(notice_tables) != 1 or len(notice_tables[0]["rows"]) != 2:
        raise ValueError("Hyderabad District project-notice table changed")
    title, description, start_date, _end_date, files = notice_tables[0]["rows"][1]
    combined = f"{title} {description}"
    if edition["titleToken"] not in combined or any(
        token not in combined for token in edition["descriptionTokens"]
    ):
        raise ValueError("Hyderabad District project identity or geography changed")
    if start_date != edition["noticeDate"]:
        raise ValueError("Hyderabad District project notice date changed")
    linked_documents = [
        link
        for link in extraction.get("links", [])
        if link.get("url", "").lower().endswith(".pdf") and link.get("label") in files
    ]
    distinct_documents = {link["url"] for link in linked_documents}
    if len(distinct_documents) != edition["sourceDocumentCount"]:
        raise ValueError("Hyderabad District linked notice-document count changed")
    notice_date = datetime.strptime(start_date, "%d/%m/%Y").date().isoformat()
    return [
        {
            "id": f"{doc['sha256']}:table{notice_tables[0]['table']}:project",
            "stateCode": "36",
            "financialYear": "2026-2027",
            "district": "Hyderabad",
            "districtAreaId": "hyderabad-district",
            "title": edition["projectTitle"],
            "sourceProjectId": edition["officialIds"][0],
            "officialIds": edition["officialIds"],
            "projectIdBasis": "official_project_route_and_notice_labels",
            "purpose": "transport" if "Corridor" in edition["projectTitle"] else "infrastructure",
            "stage": edition["stage"],
            "stageDate": notice_date,
            "stageDateBasis": "district_notice_start_date",
            "publishingAuthority": "District Collector, Hyderabad",
            "implementingAgency": edition["implementingAgency"],
            "mandals": edition["mandals"],
            "villages": edition["villages"],
            "location": None,
            "locationPrecision": "district",
            "projectCostRupees": None,
            "contractAmountRupees": None,
            "paymentAmountRupees": None,
            "completionDate": None,
            "linkedNoticeDocumentCount": len(distinct_documents),
            "reviewStatus": "awaiting_review",
            "publicationApproved": False,
            "source": reference(
                doc,
                f"Official Hyderabad District notice table {notice_tables[0]['table']}, row 1; notice date {notice_date}; {len(distinct_documents)} linked notice PDF(s) observed but not normalized",
            ),
            "notes": "The District Collector page establishes a named project, district geography and a land-acquisition notice stage only. It does not establish administrative or financial sanction, project cost, contract award, expenditure, payment, physical progress, completion, a precise map point or the identity of affected people. Linked gazettes remain private source material and are not published by this candidate.",
        }
    ]


def rangareddy_district_land_acquisition_projects(doc, extraction):
    """Project headers only; affected-party schedules remain private and unnormalized."""
    editions = {
        "rangareddy-himayathsagar-dargah-khaliz-khan-form-vii-2026": {
            "sha256": "12f51f19751c7cc6afcff08c52fd2416147611e6e05b9f190bb262924b651dd5",
            "financialYear": "2026-2027",
            "title": "Himayathsagar Bund Improvement and Eco Project under the Musi Riverfront Development Project",
            "sourceProjectId": "Himayathsagar Bund Improvement & Eco Project",
            "officialIds": ["Gazette No.110", "I/LA/2395/2025-2"],
            "purpose": "environment",
            "stage": "land_acquisition_public_declaration",
            "stageDate": "2026-07-13",
            "mandals": ["Gandipet"],
            "villages": ["Dargah Khaliz Khan"],
            "sourceExtent": "Ac.24.22 Gts",
            "pageCount": 6,
            "requiredTokens": [
                "GAZETTE NO.110",
                "DATED: 13.07.2026",
                "FORM VII",
                "Himayathsagar Bund Improvement & Eco",
                "Dargah Khaliz Khan",
            ],
        },
        "rangareddy-greenfield-radial-road-form-vii-2026": {
            "sha256": "5ebbda57de7c60ef4e94b70b25bab46dd50e3e45de0b1871460c2baee3764560",
            "financialYear": "2026-2027",
            "title": "Greenfield Radial Road from the Raviryal ORR interchange to Meerkhanpet, Phase I",
            "sourceProjectId": "Greenfield Radial Road Phase I: Raviryal-Meerkhanpet",
            "officialIds": ["Lr.No.G2/145/2026", "Form VII 17-09-2026"],
            "purpose": "transport",
            "stage": "land_acquisition_form_vii_publication_request",
            "stageDate": "2026-09-17",
            "mandals": ["Maheshwaram", "Kandukur"],
            "villages": ["Kongara Khurd", "Rachaloor"],
            "sourceExtent": "18.5 km project length; Ac.5.29 Gts and Ac.0.17 Gts acquisition extents",
            "pageCount": 3,
            "requiredTokens": [],
        },
        "rangareddy-mamidipally-airport-road-form-c-2025": {
            "sha256": "ce9b2711a577ecfed9f3d5787ed3cab9c7b4d20d3456149cc7fdac89fa8d946e",
            "financialYear": "2025-2026",
            "title": "New external road from Survey No. 99/1 to the airport boundary at Mamidipally",
            "sourceProjectId": "Mamidipally external road to airport boundary",
            "officialIds": ["Gazette RR No.30", "C/33/2023"],
            "purpose": "transport",
            "stage": "preliminary_land_acquisition_notification",
            "stageDate": "2025-10-11",
            "mandals": ["Balapur"],
            "villages": ["Mamidipally"],
            "sourceExtent": "Ac.3-23 Gts",
            "pageCount": 4,
            "requiredTokens": [
                "Gazette RR No. 30",
                "11th, October, 2025",
                "FORM-C",
                "New External Road from Sy.No.99/1 to Airport",
                "Mamidipally",
            ],
        },
        "rangareddy-thimmaipally-industrial-park-form-c-2026": {
            "sha256": "2bce7c4396492dea41de6fbae44dd6754d59f773467741c2bc273be68f7571e7",
            "financialYear": "2025-2026",
            "title": "Thimmaipally Industrial Park",
            "sourceProjectId": "Thimmaipally Industrial Park",
            "officialIds": ["Gazette No.56", "G1/141/2026"],
            "purpose": "industry",
            "stage": "preliminary_land_acquisition_notification",
            "stageDate": "2026-02-25",
            "mandals": ["Kandukur"],
            "villages": ["Thimmaipally"],
            "sourceExtent": "Ac.62.36½ Gts stated as required; Ac.88.16 Gts stated as proposed for acquisition (source conflict retained)",
            "pageCount": 9,
            "requiredTokens": [
                "GAZETTE NO.56",
                "Collector File No.G1/141/2026",
                "Thimmaipally",
                "Establishment of",
                "Industrial Park",
            ],
        },
        "rangareddy-chandanvelly-industrial-park-form-vii-2026": {
            "sha256": "24b666c3593c91bbe9ab672b4fe91b469bebd0f9fab943b0aa4ca495a90c3a74",
            "financialYear": "2025-2026",
            "title": "Chandanvelly Industrial Park",
            "sourceProjectId": "Chandanvelly Industrial Park",
            "officialIds": ["Gazette No.64", "G1/92/2018"],
            "purpose": "industry",
            "stage": "land_acquisition_public_declaration",
            "stageDate": "2026-03-24",
            "mandals": ["Shabad"],
            "villages": ["Chandanvelly"],
            "sourceExtent": "Ac.10-00 Gts",
            "pageCount": 2,
            "requiredTokens": [
                "GAZETTE No.64",
                "FORM VII",
                "Collector File:G1/92/2018",
                "Chandanvelly",
                "Industrial Park by TSIIC",
            ],
        },
        "rangareddy-radial-road-2-form-c-2026": {
            "sha256": "dc9e53530ee0c3c116ce2dcd0b7bf0ad33d36a747237012acf9891bb7b1245df",
            "financialYear": "2025-2026",
            "title": "Radial Road-2 from the ORR near Budvel toward Nacharam on NH-167N, Phase I",
            "sourceProjectId": "Radial Road-2 Budvel-Nacharam NH-167N",
            "officialIds": ["Gazette No.11", "I/5528/2025"],
            "purpose": "transport",
            "stage": "preliminary_land_acquisition_notification",
            "stageDate": "2026-01-07",
            "mandals": ["Shabad"],
            "villages": ["Machanpally"],
            "sourceExtent": "81 km overall project length; Phase I Ch.0+000 to Ch.25+000; 19.1650 acres proposed acquisition",
            "pageCount": 5,
            "requiredTokens": [
                "GAZETTE NO.11",
                "No. I/5528/2025",
                "Radial Road -2",
                "NH-167N",
                "Machanpally",
            ],
        },
    }
    edition = editions.get(doc["sourceId"])
    if not edition:
        return []
    if doc["stateCode"] != "36" or doc["sha256"] != edition["sha256"]:
        raise ValueError("Rangareddy District project-notice source edition changed")
    pages = extraction.get("pages", [])
    if len(pages) != edition["pageCount"]:
        raise ValueError("Rangareddy District project-notice page count changed")
    first_page = " ".join(row["text"] for row in pages[0].get("lines", []))
    if any(token not in first_page for token in edition["requiredTokens"]):
        raise ValueError("Rangareddy District project header changed")
    if not edition["requiredTokens"] and first_page:
        raise ValueError("Rangareddy scanned project notice extraction basis changed")
    if doc.get("publicationDate") != edition["stageDate"]:
        raise ValueError("Rangareddy District project notice date changed")
    return [
        {
            "id": f"{doc['sha256']}:p1:project-header",
            "stateCode": "36",
            "financialYear": edition["financialYear"],
            "district": "Rangareddy",
            "districtAreaId": "rangareddy-district",
            "title": edition["title"],
            "sourceProjectId": edition["sourceProjectId"],
            "officialIds": edition["officialIds"],
            "projectIdBasis": "official_gazette_or_notice_identifiers",
            "purpose": edition["purpose"],
            "stage": edition["stage"],
            "stageDate": edition["stageDate"],
            "stageDateBasis": "printed_notice_or_gazette_date",
            "publishingAuthority": "District Collector, Rangareddy",
            "mandals": edition["mandals"],
            "villages": edition["villages"],
            "sourceExtent": edition["sourceExtent"],
            "location": None,
            "locationPrecision": "district",
            "projectCostRupees": None,
            "contractAmountRupees": None,
            "paymentAmountRupees": None,
            "completionDate": None,
            "sourceDocumentContainsAffectedPartyRecords": True,
            "reviewStatus": "awaiting_review",
            "publicationApproved": False,
            "source": reference(
                doc,
                "Original PDF page 1 project header and notice identifiers only; affected-party schedule deliberately excluded",
            ),
            "notes": "The official land-acquisition document establishes project identity, named district geography and an acquisition-stage notice only. It does not establish financial sanction, total project cost, contract award, expenditure, payment, progress, completion or a precise map point. The original may contain affected-party records and must remain private; no names or parcel-level schedule data are normalized.",
        }
    ]


def medchal_malkajgiri_district_land_acquisition_projects(doc, extraction):
    """Project headers only; affected-party and compensation schedules stay private."""
    editions = {
        "medchal-madharam-industrial-park-form-c-2024": {
            "sha256": "3ef1e15be573f1fd7f040c0741178191f19f1cd40262c5579638a8599de7c171",
            "financialYear": "2024-2025",
            "title": "Madharam Industrial Park",
            "sourceProjectId": "Madharam Industrial Park",
            "officialIds": ["Gazette MMD-11", "B/107/2024", "G2/1992/2024"],
            "purpose": "industry",
            "stage": "preliminary_land_acquisition_notification",
            "stageDate": "2024-12-06",
            "mandals": ["Ghatkesar"],
            "villages": ["Madharam"],
            "sourceExtent": "Ac.33-19 Gts",
            "pageCount": 4,
            "requiredTokens": [
                "Gazette No.MMD - 11",
                "FILE NO. G2/1992/2024",
                "Madharam Village, Ghatkesar Mandal",
                "Establishment of Industrial Park",
            ],
            "sourceCaveat": None,
        },
        "medchal-kaleshwaram-ravalkola-link-form-c-2021": {
            "sha256": "7baefba9d73f9f6e3840f69385de8a2ab5e75ccf71b5784b85c8acb48334eeed",
            "financialYear": "2021-2022",
            "title": "Kaleshwaram Project Ravalkola Link Canal System, pump house and substation",
            "sourceProjectId": "Kaleshwaram Ravalkola Link Canal System",
            "officialIds": ["Gazette MMD-6", "D/614/2021"],
            "purpose": "irrigation",
            "stage": "preliminary_land_acquisition_notification",
            "stageDate": "2021-10-07",
            "mandals": ["Shamirpet"],
            "villages": ["Shamirpet"],
            "sourceExtent": "Ac.1-20 Gts",
            "pageCount": 3,
            "requiredTokens": [],
            "sourceCaveat": "The source is image-only in the repository extractor; its project identity is bounded by the official context page and pinned PDF hash.",
        },
        "medchal-lothukunta-sh01-corridor-award-2026": {
            "sha256": "7bf3670fda0db5e4d967f7f608f9ce5b7b4878450f85bfd7e1883113e60aca8e",
            "financialYear": "2025-2026",
            "title": "Paradise Junction to Shamirpet ORR Junction elevated corridor on SH-01 at Lothukunta",
            "sourceProjectId": "Paradise-Shamirpet SH-01 corridor: Lothukunta award",
            "officialIds": ["C/97/2024/lothukunta", "G2/781/2024", "Gazette MMD-08"],
            "purpose": "transport",
            "stage": "land_acquisition_award",
            "stageDate": "2026-03-28",
            "mandals": ["Alwal"],
            "villages": ["Lothukunta"],
            "sourceExtent": "202056 Sq.Yds in the extracted award heading; district notice page displays 2020.56 Sq.Yds (source-format conflict retained)",
            "pageCount": 13,
            "requiredTokens": [
                "C/97l2024llothukunta",
                "Dated:28.03.2026",
                "Lothukunta",
                "Elevated Corridor from Paradise",
                "Rajiv Rahadari (SH-01)-Award",
            ],
            "sourceCaveat": "The proceedings line is dated 28 March 2026 while the extracted Gazette MMD-08 line prints 28 March 2025; the conflict is retained for review.",
        },
    }
    edition = editions.get(doc["sourceId"])
    if not edition:
        return []
    if doc["stateCode"] != "36" or doc["sha256"] != edition["sha256"]:
        raise ValueError("Medchal-Malkajgiri District project-notice source edition changed")
    pages = extraction.get("pages", [])
    if len(pages) != edition["pageCount"]:
        raise ValueError("Medchal-Malkajgiri District project-notice page count changed")
    first_page = " ".join(row["text"] for row in pages[0].get("lines", []))
    if any(token not in first_page for token in edition["requiredTokens"]):
        raise ValueError("Medchal-Malkajgiri District project header changed")
    if not edition["requiredTokens"] and first_page:
        raise ValueError("Medchal-Malkajgiri scanned project notice extraction basis changed")
    if doc.get("publicationDate") != edition["stageDate"]:
        raise ValueError("Medchal-Malkajgiri District project notice date changed")
    caveat = f" {edition['sourceCaveat']}" if edition["sourceCaveat"] else ""
    return [
        {
            "id": f"{doc['sha256']}:p1:project-header",
            "stateCode": "36",
            "financialYear": edition["financialYear"],
            "district": "Medchal-Malkajgiri",
            "districtAreaId": "medchal-malkajgiri-district",
            "title": edition["title"],
            "sourceProjectId": edition["sourceProjectId"],
            "officialIds": edition["officialIds"],
            "projectIdBasis": "official_gazette_or_notice_identifiers",
            "purpose": edition["purpose"],
            "stage": edition["stage"],
            "stageDate": edition["stageDate"],
            "stageDateBasis": "printed_notice_gazette_or_proceedings_date",
            "publishingAuthority": "District Collector, Medchal-Malkajgiri",
            "mandals": edition["mandals"],
            "villages": edition["villages"],
            "sourceExtent": edition["sourceExtent"],
            "location": None,
            "locationPrecision": "district",
            "projectCostRupees": None,
            "contractAmountRupees": None,
            "paymentAmountRupees": None,
            "completionDate": None,
            "sourceDocumentContainsAffectedPartyRecords": True,
            "reviewStatus": "awaiting_review",
            "publicationApproved": False,
            "source": reference(
                doc,
                "Original PDF page 1 project header and notice identifiers only; affected-party and compensation schedules deliberately excluded",
            ),
            "notes": "The official land-acquisition document establishes project identity, named district geography and an acquisition-stage record only. It does not establish financial sanction, total project cost, contract award, expenditure, payment, progress, completion or a precise map point. The original may contain affected-party records and compensation details and must remain private; no names, parcel schedules or award amounts are normalized."
            + caveat,
        }
    ]


def vikarabad_district_land_acquisition_projects(doc, extraction):
    """Project headers only; affected-party and compensation schedules stay private."""
    editions = {
        "vikarabad-kp-laxmidevipalli-reservoir-gazette-2026": {
            "sha256": "e75cd25f851775290b0ce63b9eb0a20979a3209712bfce2d30292cd46091cf8c",
            "financialYear": "2026-2027",
            "title": "K.P. Laxmidevipalli Balancing Reservoir under the Palamuru-Rangareddy Lift Irrigation Scheme",
            "sourceProjectId": "PRLIS K.P. Laxmidevipalli Balancing Reservoir",
            "officialIds": ["Gazette VKB-291/2026", "PRLIS"],
            "purpose": "irrigation",
            "stage": "land_acquisition_project_notice",
            "stageDate": "2026-11-23",
            "stageDateBasis": "district_notice_start_date",
            "publishingAuthority": "District Collector, Vikarabad",
            "mandals": ["Pargi"],
            "villages": ["Syedpally"],
            "sourceExtent": "Ac.853.24 Gts (more or less)",
            "pageCount": 1,
            "requiredTokens": [
                "Gazette No. VKB-291 /2026",
                "Ac- 853.24 Gts (more or less)",
                "SYEDPALLY Village,Pargi Mandal",
                "K.P. Laxmidevipalli",
                "Palamuru- Rangareddy",
            ],
            "sourceCaveat": "The collected official PDF is a project-header wrapper linking to a separate gazette; it does not by itself establish a more specific statutory acquisition stage.",
        },
        "vikarabad-additional-rob-section-21-notice-2026": {
            "sha256": "c9f5e1b11cfc97c4a277f96f475fbe504575f90b027e081415e51d661c371f23",
            "financialYear": "2026-2027",
            "title": "Additional railway overbridge and improvements to the existing ROB in Vikarabad town",
            "sourceProjectId": "Vikarabad additional ROB and existing ROB improvements",
            "officialIds": ["B/1557/2024", "Gazette VKB-04/2025", "Gazette VKB-44/2026"],
            "purpose": "transport",
            "stage": "land_acquisition_section_21_claims_notice",
            "stageDate": "2026-10-30",
            "stageDateBasis": "printed_notice_date",
            "publishingAuthority": "Land Acquisition Officer and Revenue Divisional Officer, Vikarabad",
            "mandals": ["Vikarabad"],
            "villages": ["Yennepally", "Vikarabad", "Gangaram"],
            "sourceExtent": "Land in Yennepally, Vikarabad and Gangaram villages; aggregate extent is not stated in the project header",
            "pageCount": 2,
            "requiredTokens": [],
            "sourceCaveat": "The source is image-only in the repository extractor; its identity is bounded by the official district context page and pinned PDF hash.",
        },
        "vikarabad-eerlapally-right-main-canal-form-vi-2026": {
            "sha256": "aa87ee7543ab081ec5544a6602506de4745a139c5085eb2b2d162d9ec431e5a8",
            "financialYear": "2026-2027",
            "title": "Eerlapally Right Main Canal under the Makthal-Narayanpet-Kodangal Lift Irrigation Scheme",
            "sourceProjectId": "MNK Lift Irrigation Scheme Eerlapally Right Main Canal",
            "officialIds": ["Gazette VKB-118/2026", "G/1478/2026"],
            "purpose": "irrigation",
            "stage": "preliminary_land_acquisition_notification",
            "stageDate": "2026-08-17",
            "stageDateBasis": "district_form_register_date",
            "publishingAuthority": "District Collector, Vikarabad",
            "mandals": ["Doulthabad"],
            "villages": ["Eerlapally"],
            "sourceExtent": "Ac.20.12 Gts",
            "pageCount": 7,
            "requiredTokens": [
                "FORM-VI",
                "Ac. 20.12 gts.",
                "Eerlapally Village & Doulthabad Mandal",
                "Eerlapally Right Main Canal",
                "Makthal-Narayanpet-Kodangal Lift",
            ],
            "sourceCaveat": None,
        },
    }
    edition = editions.get(doc["sourceId"])
    if not edition:
        return []
    if doc["stateCode"] != "36" or doc["sha256"] != edition["sha256"]:
        raise ValueError("Vikarabad District project-notice source edition changed")
    pages = extraction.get("pages", [])
    if len(pages) != edition["pageCount"]:
        raise ValueError("Vikarabad District project-notice page count changed")
    first_page = " ".join(row["text"] for row in pages[0].get("lines", []))
    if any(token not in first_page for token in edition["requiredTokens"]):
        raise ValueError("Vikarabad District project header changed")
    if not edition["requiredTokens"] and first_page:
        raise ValueError("Vikarabad scanned project notice extraction basis changed")
    if doc.get("publicationDate") != edition["stageDate"]:
        raise ValueError("Vikarabad District project notice date changed")
    caveat = f" {edition['sourceCaveat']}" if edition["sourceCaveat"] else ""
    return [
        {
            "id": f"{doc['sha256']}:p1:project-header",
            "stateCode": "36",
            "financialYear": edition["financialYear"],
            "district": "Vikarabad",
            "districtAreaId": "vikarabad-district",
            "title": edition["title"],
            "sourceProjectId": edition["sourceProjectId"],
            "officialIds": edition["officialIds"],
            "projectIdBasis": "official_gazette_or_notice_identifiers",
            "purpose": edition["purpose"],
            "stage": edition["stage"],
            "stageDate": edition["stageDate"],
            "stageDateBasis": edition["stageDateBasis"],
            "publishingAuthority": edition["publishingAuthority"],
            "mandals": edition["mandals"],
            "villages": edition["villages"],
            "sourceExtent": edition["sourceExtent"],
            "location": None,
            "locationPrecision": "district",
            "projectCostRupees": None,
            "contractAmountRupees": None,
            "paymentAmountRupees": None,
            "completionDate": None,
            "sourceDocumentContainsAffectedPartyRecords": True,
            "reviewStatus": "awaiting_review",
            "publicationApproved": False,
            "source": reference(
                doc,
                "Original PDF project header and official notice identifiers only; affected-party, parcel and compensation schedules deliberately excluded",
            ),
            "notes": "The official district record establishes project identity, named district geography and a land-acquisition-stage record only. It does not establish financial sanction, total project cost, contract award, expenditure, payment, progress, completion or a precise map point. Detailed originals and linked gazettes may contain affected-party, parcel or compensation records and must remain private; none are normalized."
            + caveat,
        }
    ]


def assam_sector_expenditure(doc, extraction):
    facts = []
    account = None
    category = None
    for page in extraction["pages"]:
        heading = " ".join(r["text"] for r in page["lines"][:8])
        if "ABSTRACT REPORT OF STATE EXPENDITURE - 2025-26" not in heading and page["page"] == 1:
            raise ValueError("Assam edition changed")
        if "Lakhs" not in heading or "2025-04-01 to 2026-03-31" not in heading:
            raise ValueError("Assam fiscal scope/unit changed")
        for index, row in enumerate(page["lines"]):
            text = row["text"].strip()
            if text in ["REVENUE ACCOUNT", "CAPITAL ACCOUNT"]:
                account = text
                continue
            if re.match(r"^[A-G]\.\s", text):
                category = text
                continue
            if not re.match(r"^\([a-z]\)\s", text):
                continue
            # First four numeric columns have fixed documentary meanings:
            # original budget, revised budget, previous-year progressive spend,
            # requested-year progressive spend. Utilisation ratios follow.
            m = re.match(
                r"^\([a-z]\)\s+(.+?)\s{2,}(-?[\d,]+\.\d+\s+-?[\d,]+\.\d+\s+-?[\d,]+\.\d+\s+-?[\d,]+\.\d+)\b",
                row["text"].strip(),
            )
            if not m:
                continue
            label = m[1].strip()
            values = m[2].split()
            if index + 1 < len(page["lines"]):
                continuation = page["lines"][index + 1]["text"].strip()
                if (
                    continuation
                    and not re.search(r"\d", continuation)
                    and not re.match(r"^[A-G]\.\s|^\([a-z]\)", continuation)
                ):
                    label += " " + continuation
            facts.append(
                {
                    "id": f"{doc['sha256']}:p{page['page']}:l{row['line']}",
                    "stateCode": "18",
                    "financialYear": "2025-2026",
                    "purposeLabel": label,
                    "sourceAccount": account,
                    "sourceCategory": category,
                    "measure": "reported_spent",
                    "estimate": "not_applicable",
                    "sourceUnit": "lakh",
                    "sourceActual": values[3],
                    "sourceOriginalBudget": values[0],
                    "sourceRevisedBudget": values[1],
                    "amountRupees": rupees(values[3], "lakh"),
                    "periodStart": "2025-04-01",
                    "periodEnd": "2026-03-31",
                    "classification": "mixed_or_unresolved",
                    "reviewStatus": "awaiting_production_source_confirmation",
                    "source": reference(
                        doc,
                        f"PDF page {page['page']}, line {row['line']}; 2025–26 Progressive Expenditure column; source lakh",
                    ),
                    "notes": "Government-hosted test-labelled reporting endpoint. Confirm production provenance, posted-account completeness and reconcile control totals before publication. The requested full-year filter is not proof of complete final accounts. Includes operating expenditure; maintenance/development split requires detailed heads. No individual payment or project allocation.",
                }
            )
    return facts


def telangana_budget(doc, extraction):
    """Explicit 2026–27 brief tables; keep overlapping schemes/heads separate."""
    pages = {p["page"]: p["lines"] for p in extraction["pages"]}
    first = " ".join(r["text"] for r in pages[1])
    if not re.search(r"B\s*u\s*d\s*g\s*e\s*t\s+2026-27", first):
        raise ValueError("Telangana budget edition changed")
    facts = []

    def record(page, row, label, amount, table, **extra):
        classification = "mixed_or_unresolved"
        if "maintenance" in label.lower():
            classification = "maintenance_or_mixed_requires_review"
        if any(
            v in label.lower()
            for v in [
                "office expenses",
                "advertisements",
                "legislature secretariat",
                "general administration",
            ]
        ):
            classification = "administrative_context"
        return {
            "id": f"{doc['sha256']}:p{page}:l{row['line']}:{extra.get('financialYear', '2026-2027')}",
            "stateCode": "36",
            "financialYear": "2026-2027",
            "purposeLabel": label,
            "measure": "allocated",
            "estimate": "original",
            "unit": "crore",
            "sourceTotal": amount,
            "amountRupees": rupees(amount, "crore"),
            "classification": classification,
            "aggregation": "non_additive_budget_table_row",
            "origin": "state_budget_including_transfers",
            "reviewStatus": "awaiting_review",
            "source": reference(
                doc, f"PDF page {page}, Table {table}, line {row['line']}; source crore"
            ),
            "notes": "Scheme, department and capital-work tables overlap. Never sum them together. Includes operating expenditure and possibly Union transfers; development classification and source rights require review. Allocation is not expenditure or an individual payment.",
            **extra,
        }

    scheme_numbers = []
    for page in (15, 16, 17):
        header = " ".join(r["text"] for r in pages[page][:10])
        if not re.search(r"Table\s*-\s*10", header) or not re.search(r"2026-27", header):
            raise ValueError("Telangana scheme header changed")
        if page == 15 and not re.search(r"in\s+crore", header, re.I):
            raise ValueError("Telangana scheme unit changed")
        for index, row in enumerate(pages[page]):
            m = re.match(r"^\s*(\d{1,2})\s+(.+?)\s{2,}(\d[\d,]*)\s*$", row["text"])
            if not m:
                continue
            label = m[2].strip()
            if index + 1 < len(pages[page]):
                tail = pages[page][index + 1]["text"].strip()
                if (
                    tail
                    and not re.search(r"\d", tail)
                    and not tail.startswith(("Table", "Budget", "Sl."))
                ):
                    label += " " + tail
            scheme_numbers.append(int(m[1]))
            facts.append(
                record(page, row, label, m[3], "10", budgetTableScope="selected_scheme_allocations")
            )
    if scheme_numbers != list(range(1, 70)):
        raise ValueError("Telangana selected scheme rows changed")
    for page, table, expected in [(18, 11, 30), (19, 12, 28)]:
        header = " ".join(r["text"] for r in pages[page][:10])
        if not re.search(rf"Table\s*-\s*{table}\b", header, re.I) or not re.search(
            r"in\s+crore", header, re.I
        ):
            raise ValueError("Telangana department/capital table changed")
        if page == 18 and not all(v in header for v in ("Establishment", "Scheme", "Grand Total")):
            raise ValueError("Telangana component meanings changed")
        if page == 19 and "2026-27 B.E." not in header:
            raise ValueError("Telangana capital fiscal column changed")
        numbers = []
        for row in pages[page]:
            pattern = (
                r"^\s*(\d{1,2})\s+(.+?)\s{2,}(\d[\d,]*)\s+(\d[\d,]*)\s+(\d[\d,]*)\s*$"
                if page == 18
                else r"^\s*(\d{1,2})\s+(.+?)\s{2,}(\d[\d,]*)\s*$"
            )
            m = re.match(pattern, row["text"])
            if not m:
                continue
            numbers.append(int(m[1]))
            extra = {
                "budgetTableScope": "department_total" if page == 18 else "department_capital_works"
            }
            amount = m[5] if page == 18 else m[3]
            if page == 18:
                extra["components"] = [
                    {"label": "Establishment", "amountRupees": rupees(m[3], "crore")},
                    {"label": "Scheme", "amountRupees": rupees(m[4], "crore")},
                ]
                extra["printedArithmeticDifferenceCrore"] = str(
                    Decimal(amount.replace(",", ""))
                    - Decimal(m[3].replace(",", ""))
                    - Decimal(m[4].replace(",", ""))
                )
            facts.append(record(page, row, m[2].strip(), amount, str(table), **extra))
        if numbers != list(range(1, expected + 1)):
            raise ValueError("Telangana department/capital row count changed")
    page = 12
    header = " ".join(r["text"] for r in pages[page][:10])
    if not all(
        v in header
        for v in ("Accounts 2023-24", "Accounts 2024-25", "R.E 2025-26", "B.E 2026-27", "in Crores")
    ):
        raise ValueError("Telangana irrigation year/unit columns changed")
    irrigation = []
    for row in pages[page]:
        m = re.match(
            r"^\s*(.+?)\s{2,}(-?[\d,]+\.\d{2})\s+(-?[\d,]+\.\d{2})\s+(-?[\d,]+\.\d{2})\s+(-?[\d,]+\.\d{2})\s*$",
            row["text"],
        )
        if not m or m[1].strip() == "Total":
            continue
        irrigation.append(m[1].strip())
        for fy, edition, column in [("2025-2026", "revised", 4), ("2026-2027", "original", 5)]:
            facts.append(
                record(
                    page,
                    row,
                    m[1].strip(),
                    m[column],
                    "7",
                    financialYear=fy,
                    estimate=edition,
                    budgetTableScope="irrigation_subsector",
                )
            )
    if len(irrigation) != 4:
        raise ValueError("Telangana irrigation row count changed")
    return facts


def telangana_maud_hyderabad_budget(doc, extraction):
    """HYDRAA Demand XVII totals; allocations only, with no project/payment inference."""
    if doc["sourceId"] != "telangana-maud-demand-17-2026":
        return []
    if (
        doc["stateCode"] != "36"
        or doc["sha256"] != "dccc41cfedc0f973ef4ac1b6a58694d10313ee3edcab1cb117c7f4ea0cde104b"
    ):
        raise ValueError("Telangana MA&UD source edition changed")

    pages = {page["page"]: page["lines"] for page in extraction["pages"]}
    result = []
    layouts = [
        (10, "Establishment Summary", "hyderabad_agency_establishment_total"),
        (30, "Schemes Summary", "hyderabad_agency_scheme_total"),
    ]
    for page_number, heading, scope in layouts:
        lines = pages.get(page_number)
        if not lines:
            raise ValueError(f"Telangana MA&UD source page {page_number} unavailable")
        header = " ".join(row["text"] for row in lines[:10])
        if not all(
            token in header
            for token in (
                heading,
                "Rupees in Lakhs",
                "2024-25",
                "2025-26",
                "2026-27",
                "HYDERABAD DISASTER RESPONSE",
                "ASSET PROTECTION AGENCY",
                "(HYDRAA)",
            )
        ):
            raise ValueError(f"Telangana MA&UD {heading} header changed")
        source_row = next(
            (row for row in lines if re.search(r"\b2217\s+Urban Development\b", row["text"])),
            None,
        )
        if source_row is None:
            raise ValueError(f"Telangana MA&UD {heading} source row changed")
        values = re.findall(r"\.{2,3}|-?\d[\d,]*\.\d{2}", source_row["text"])
        if len(values) != 4:
            raise ValueError(f"Telangana MA&UD {heading} fiscal columns changed")

        for financial_year, estimate, column in [
            ("2025-2026", "original", 1),
            ("2025-2026", "revised", 2),
            ("2026-2027", "original", 3),
        ]:
            source_amount = values[column]
            result.append(
                {
                    "id": f"{doc['sha256']}:p{page_number}:head2217:{scope}:{financial_year}:{estimate}",
                    "stateCode": "36",
                    "financialYear": financial_year,
                    "purposeLabel": "Hyderabad Disaster Response and Asset Protection Agency (HYDRAA)",
                    "measure": "allocated",
                    "estimate": estimate,
                    "unit": "lakh",
                    "sourceAmount": source_amount,
                    "amountRupees": rupees(source_amount, "lakh"),
                    "aggregation": scope,
                    "budgetTableScope": "agency_demand_component",
                    "origin": "state_budget_including_transfers",
                    "sourceDemandCode": "XVII",
                    "sourceHeadCode": "2217",
                    "sourceGeographyLabel": "Hyderabad Disaster Response and Asset Protection Agency (HYDRAA)",
                    "geographicPrecision": "agency_scope_not_resolved_to_project_or_locality",
                    "classification": "administrative_context"
                    if scope == "hyderabad_agency_establishment_total"
                    else "mixed_or_unresolved",
                    "reviewStatus": "awaiting_review",
                    "publicationApproved": False,
                    "source": reference(
                        doc,
                        f"Original PDF page {page_number}, {heading}, Head 2217 Urban Development row; {financial_year} {estimate} estimate column; source unit lakh",
                    ),
                    "notes": "Agency-level state budget estimate, not actual expenditure, a project allocation, a contract, or payment. Establishment and scheme totals are separate components and must not be added to Demand XVII totals again. The agency name establishes source attribution to HYDRAA; it does not provide a project location, ward, contractor, recipient, or completion evidence.",
                }
            )
    if len(result) != 6:
        raise ValueError("Telangana MA&UD HYDRAA fiscal row count changed")
    return result


def telangana_maud_hyderabad_capital_loans(doc, extraction):
    """Explicit Hyderabad loan subheads; budget estimates, never releases or payments."""
    if doc["sourceId"] != "telangana-maud-demand-17-2026":
        return []
    if (
        doc["stateCode"] != "36"
        or doc["sha256"] != "dccc41cfedc0f973ef4ac1b6a58694d10313ee3edcab1cb117c7f4ea0cde104b"
    ):
        raise ValueError("Telangana MA&UD source edition changed")

    pages = {page["page"]: page["lines"] for page in extraction["pages"]}
    for page_number in (13, 14):
        lines = pages.get(page_number)
        if not lines:
            raise ValueError(f"Telangana MA&UD source page {page_number} unavailable")
        header = " ".join(row["text"] for row in lines[:10])
        if not all(
            token in header
            for token in (
                "DEMAND",
                "MUNICIPAL ADMINISTRATION AND URBAN DEVELOPMENT",
                "Establishment",
                "Rupees in Lakhs",
                "2024-25",
                "2025-26",
                "2026-27",
            )
        ):
            raise ValueError(f"Telangana MA&UD page {page_number} header changed")

    subheads = [
        {
            "code": "07",
            "labelPage": 13,
            "totalPage": 13,
            "labelFragments": ("Loans To Hyderabad Metro", "Water Supply & Sewerage Board"),
            "label": "Loans to Hyderabad Metro Water Supply & Sewerage Board",
            "sourceMajorHead": "6215",
        },
        {
            "code": "08",
            "labelPage": 13,
            "totalPage": 13,
            "labelFragments": (
                "Loans To Hyderabad Metro",
                "Water Supply & Sewerage Board for",
                "Development Works",
            ),
            "label": "Loans to Hyderabad Metro Water Supply & Sewerage Board for Development Works",
            "sourceMajorHead": "6215",
        },
        {
            "code": "09",
            "labelPage": 13,
            "totalPage": 14,
            "labelFragments": (
                "Loans to Hyderabad Metro",
                "Water Supply & Sewerage Board for",
                "Sunkishala Intake Project KDWSP",
            ),
            "label": "Loans to Hyderabad Metro Water Supply & Sewerage Board for Sunkishala Intake Project KDWSP",
            "sourceMajorHead": "6215",
        },
        {
            "code": "04",
            "labelPage": 14,
            "totalPage": 14,
            "labelFragments": ("Loans to HMRL for", "Hyderabad Metro Rail Project"),
            "label": "Loans to HMRL for Hyderabad Metro Rail Project",
            "sourceMajorHead": "6217",
        },
    ]
    result = []
    for subhead in subheads:
        label_lines = pages[subhead["labelPage"]]
        label_index = next(
            (
                index
                for index, row in enumerate(label_lines)
                if f"S.H.({subhead['code']})" in row["text"]
                and subhead["labelFragments"][0] in row["text"]
            ),
            None,
        )
        if label_index is None:
            raise ValueError(f"Telangana MA&UD Hyderabad subhead {subhead['code']} missing")
        label_context = " ".join(row["text"] for row in label_lines[label_index : label_index + 4])
        if not all(fragment in label_context for fragment in subhead["labelFragments"]):
            raise ValueError(f"Telangana MA&UD Hyderabad subhead {subhead['code']} label changed")

        total_lines = (
            label_lines[label_index:]
            if subhead["labelPage"] == subhead["totalPage"]
            else pages[subhead["totalPage"]]
        )
        total_rows = [row for row in total_lines if f"Total S.H.({subhead['code']})" in row["text"]]
        if not total_rows:
            raise ValueError(f"Telangana MA&UD Hyderabad subhead {subhead['code']} total changed")
        values = re.findall(r"\.{2,3}|-?\d[\d,]*\.\d{2}", total_rows[0]["text"])
        if len(values) != 4:
            raise ValueError(
                f"Telangana MA&UD Hyderabad subhead {subhead['code']} fiscal columns changed"
            )

        for financial_year, estimate, column in [
            ("2025-2026", "original", 1),
            ("2025-2026", "revised", 2),
            ("2026-2027", "original", 3),
        ]:
            source_amount = values[column]
            result.append(
                {
                    "id": f"{doc['sha256']}:p{subhead['totalPage']}:sh{subhead['code']}:loan:{financial_year}:{estimate}",
                    "stateCode": "36",
                    "financialYear": financial_year,
                    "purposeLabel": subhead["label"],
                    "measure": "allocated",
                    "estimate": estimate,
                    "unit": "lakh",
                    "sourceAmount": source_amount,
                    "amountRupees": rupees(source_amount, "lakh"),
                    "aggregation": "hyderabad_agency_budgeted_loan_subhead",
                    "budgetTableScope": "capital_loan_subhead",
                    "accountingInstrument": "state_budgeted_loan",
                    "origin": "state_budget_including_transfers",
                    "sourceDemandCode": "XVII",
                    "sourceMajorHead": subhead["sourceMajorHead"],
                    "sourceSubheadCode": subhead["code"],
                    "sourceObjectLabel": "001 Other Receipts",
                    "sourceGeographyLabel": subhead["label"],
                    "geographicPrecision": "named_agency_or_programme_not_project_location",
                    "classification": "mixed_or_unresolved",
                    "reviewStatus": "awaiting_review",
                    "publicationApproved": False,
                    "source": reference(
                        doc,
                        f"Original PDF pages {subhead['labelPage']}–{subhead['totalPage']}, Demand XVII, Major Head {subhead['sourceMajorHead']}, S.H.({subhead['code']}) total; {financial_year} {estimate} estimate column; source unit lakh",
                    ),
                    "notes": "Budget estimate for a state loan subhead. The source object label is retained as '001 Other Receipts'; accounting direction and treatment require review. This is not evidence that a loan was sanctioned, released, received, spent, allocated to an individual work, or became a payment to a contractor. Original and revised estimates are alternatives and must not be added together. No project location, bill, recipient, transaction date, or completion evidence is supplied.",
                }
            )
    if len(result) != 12:
        raise ValueError("Telangana MA&UD Hyderabad capital-loan row count changed")
    return result


def monthly_budget_context(doc, extraction):
    # Reuse only the verified overview field order, fiscal scope and crore unit.
    # The source heading says Budget Estimates; original/revised status is not
    # inferred from the month. Each report is an overlapping alternative.
    result = []
    for actual in monthly_accounts(doc, extraction):
        budget = actual.get("sourceBudget")
        if budget is None:
            continue
        result.append(
            {
                **actual,
                "id": actual["id"] + ":budget-column",
                "measure": "allocated",
                "estimate": "source_reported_budget_edition_unspecified",
                "amountRupees": rupees(budget, "crore"),
                "sourceTotal": budget,
                "budgetTableScope": "cag_overview_budget_context",
                "aggregation": "overview_parent",
                "classification": "broad_financial_context",
                "budgetEditionStatus": "original_revised_or_amended_not_stated",
                "periodEnd": actual["financialYear"][5:] + "-03-31",
                "periodBasis": "annual_budget_estimate_in_report",
                "sourceReportCutoff": actual["periodEnd"],
                "source": {
                    **actual["source"],
                    "locator": actual["source"]["locator"].split(";")[0]
                    + "; Budget Estimates column; source crore; original/revised edition not stated",
                },
                "overlapGroup": f"{doc['stateCode']}:{actual['financialYear']}:{actual['purposeLabel'].lower()}:cag_budget_context",
                "notes": "Explicit budget-estimate column in a provisional accounts overview. Not development-only or a programme ledger. Different months and original state-budget tables overlap; do not add. The report cutoff is not a payment date.",
            }
        )
    return result


def main():
    total = {"budgetCandidates": 0, "projectCandidates": 0, "expenditureCandidates": 0}
    nhidcl = {}
    master = BASE / "nhidcl-tables.json"
    if master.exists():
        original = json.loads(master.read_text())
        names = {name: code for code, name in STATES}
        for table in original["tables"]:
            for row in table[1:]:
                if len(row) != 20 or not (row[0] or "").isdigit():
                    raise ValueError("NHIDCL table schema/row changed")
                name = " ".join((row[1] or "").split()).replace(" (MMLP)", "")
                code = names.get(name)
                if not code:
                    continue  # UT records remain in the unchanged master original.

                def clean(i):
                    return " ".join((row[i] or "").split()) or None

                def date(i):
                    v = clean(i)
                    if v in (None, "-"):
                        return None
                    try:
                        return datetime.strptime(v, "%d/%m/%Y").date().isoformat()
                    except ValueError:
                        return None

                completion = date(17)
                status = clean(4)
                # The requested scope includes work active at the source cutoff
                # and reported completions during the two financial years.
                if status == "Completed" and (
                    completion is None or not "2025-04-01" <= completion <= "2026-08-31"
                ):
                    continue
                upn = re.sub(r"\s+", "", row[3] or "")
                if not upn:
                    raise ValueError("NHIDCL official project identity missing")
                record = {
                    "id": f"{original['source']['sha256']}:UPN:{upn}",
                    "stateCode": code,
                    "sourceProjectId": upn,
                    "projectIdBasis": "official_pmp_upn",
                    "title": clean(5),
                    "contractorName": contractor_name(clean(18)),
                    "contractorNameSource": clean(18),
                    "stage": status,
                    "projectCostRupees": rupees(clean(9) or "-", "crore"),
                    "sourceCost": clean(9),
                    "costBasis": "total_project_cost",
                    "contractAmountRupees": rupees(clean(10) or "-", "crore"),
                    "awardDateSource": clean(11),
                    "awardDate": date(11),
                    "reportedCompletionDate": completion,
                    "physicalProgressSource": clean(13),
                    "financialProgressSource": clean(14),
                    "financialYear": None,
                    "sourceSnapshotYear": "2026-2027",
                    "periodEnd": "2026-08-31",
                    "paymentAmountRupees": None,
                    "location": None,
                    "reviewStatus": "awaiting_review",
                    "source": reference(
                        original["source"],
                        f"PDF page 2, official UPN {upn}, table row {row[0]}; as of 31 August 2026",
                    ),
                    "notes": "Lifetime project cost and awarded contract cost, not annual expenditure. Financial progress is retained as a percentage and never multiplied into paid money. Coordinates, allocated payments and certificate-backed completion are not supplied. Completed works outside the two-year window remain only in the preserved original.",
                }
                nhidcl.setdefault(code, []).append(record)
    for checkpoint in sorted(BASE.glob("*/checkpoint.json")):
        data = json.loads(checkpoint.read_text())
        facts = []
        projects = []
        expenditure = []
        for doc in data["documents"]:
            extraction = json.loads((ROOT / doc["extraction"]).read_text())
            supplement = BASE / data["code"] / "full-text" / f"{doc['sha256']}.json"
            if supplement.exists():
                full = json.loads(supplement.read_text())
                if full["sourceSha256"] != doc["sha256"]:
                    raise ValueError("Full-text supplement changed original identity")
                extraction = {**extraction, "pages": full["pages"]}
            if doc["sourceId"] == "ap-budget-2026-glance":
                facts += ap_budget(doc, extraction)
            if doc["sourceId"] == "telangana-budget-2026-linked-1":
                facts += telangana_budget(doc, extraction)
            facts += telangana_maud_hyderabad_budget(doc, extraction)
            facts += telangana_maud_hyderabad_capital_loans(doc, extraction)
            projects += hyderabad_district_land_acquisition_projects(doc, extraction)
            projects += rangareddy_district_land_acquisition_projects(doc, extraction)
            projects += medchal_malkajgiri_district_land_acquisition_projects(doc, extraction)
            projects += vikarabad_district_land_acquisition_projects(doc, extraction)
            facts += additional_budget_records(doc, extraction)
            facts += remaining_budget_records(doc, extraction)
            facts += ap_programmes(doc, extraction)
            facts += assam_current_heads(doc, extraction)
            facts += hp_current_heads(doc, extraction)
            facts += cg_afs_heads(doc, extraction)
            facts += maharashtra_targeted_programmes(doc, extraction)
            facts += manipur_current_heads(doc, extraction)
            facts += haryana_programmes(doc, extraction)
            facts += karnataka_regional_programmes(doc, extraction)
            facts += tamil_inspected_revenue_heads(doc, extraction)
            facts += goa_current_heads(doc, extraction)
            facts += goa_demand_major_heads(doc, extraction)
            facts += goa_demand_budget_summaries(doc, extraction)
            facts += sikkim_sic_budget_heads(doc, extraction)
            expenditure += jharkhand_crossreferenced_june_actuals(doc, extraction)
            inspected_budget, inspected_actual = inspected_accounts(doc)
            facts += inspected_budget
            expenditure += inspected_actual
            if doc["sourceKind"] == "reported_expenditure":
                expenditure += monthly_accounts(doc, extraction)
                facts += monthly_budget_context(doc, extraction)
            expenditure += hmda_financial_expenditure(doc, extraction)
            if doc["sourceId"] == "assam-expenditure-2025":
                expenditure += assam_sector_expenditure(doc, extraction)
            if doc["sourceKind"] in (
                "projects_tenders_awards",
                "projects_contractors_progress",
                "procurement_report",
            ):
                projects += source_projects(doc, extraction)
        # A dated official-ID master edition supersedes the undated HTML row
        # suggestions for this private view; both unchanged originals remain.
        if data["code"] in nhidcl:
            projects = [p for p in projects if p["projectIdBasis"] != "source_row_only"] + nhidcl[
                data["code"]
            ]
        candidate_path = checkpoint.parent / "candidates.json"
        if candidate_path.exists():
            previous = candidate_path.read_bytes()
            previous_hash = hashlib.sha256(previous).hexdigest()
            archive = checkpoint.parent / "candidate-editions" / f"{previous_hash}.json"
            if not archive.exists():
                archive.parent.mkdir(parents=True, exist_ok=True)
                archive.write_bytes(previous)
                archive.chmod(0o600)
        identities = [r["id"] for r in facts + expenditure + projects]
        if len(identities) != len(set(identities)):
            raise ValueError(f"{data['state']}: duplicate normalized identities")
        write(
            candidate_path,
            {
                "version": "state-development-candidates/1",
                "updatedAt": now(),
                "stateCode": data["code"],
                "financialYears": ["2025-2026", "2026-2027"],
                "budgetCandidates": facts,
                "expenditureCandidates": expenditure,
                "projectCandidates": projects,
                "publication": "private_only",
                "approved": False,
            },
        )
        total["budgetCandidates"] += len(facts)
        total["projectCandidates"] += len(projects)
        total["expenditureCandidates"] += len(expenditure)
    print(json.dumps(total))


if __name__ == "__main__":
    main()
