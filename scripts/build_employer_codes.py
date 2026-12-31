"""Build sharia_screener/data/employer_codes.json from the Labor Department's Form 5500 files.

    python scripts/build_employer_codes.py F_5500_2024_Latest.zip F_5500_2025_Latest.zip

Files, updated monthly: https://www.dol.gov/agencies/ebsa/about-ebsa/our-activities/public-disclosure/foia/form-5500-datasets
Give the years oldest first: an employer's newest year replaces its older ones.
Only employers with a code listed in CODES are kept. A harmless code is left out on
purpose, because it must never clear a company.
"""
import csv
import io
import json
import sys
import zipfile
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

# Smaller employers are private firms: leaving them out keeps the file small and people out of it.
MIN_MEMBERS = 100
OUT = Path(__file__).parents[1] / "sharia_screener" / "data" / "employer_codes.json"

ALCOHOL = ("prohibited", "§2/1", "Alcohol is named among prohibited activities.")
TOBACCO = ("prohibited", "§2/1", "Tobacco; not named in §2/1's examples, so the owner must confirm.")
GAMBLING = ("prohibited", "§2/1", "Gambling is named among prohibited activities.")
LENDING = ("prohibited", "§2/1, §3/4/1", "Core business is interest-based (riba) lending or deposit-taking.")
INSURANCE = ("prohibited", "§2/1", "Conventional insurance; not named in §2/1's examples, so the owner must confirm.")
FINANCE = ("mixed", "", "Finance or insurance services that may earn interest or commissions on it.")
# Titles: "Codes for Principal Business Activity", 2024 Instructions for Form 5500.
CODES = {
    "312120": ("Breweries", *ALCOHOL),
    "312130": ("Wineries", *ALCOHOL),
    "312140": ("Distilleries", *ALCOHOL),
    "424800": ("Beer, Wine, & Distilled Alcoholic Beverages (wholesale)", *ALCOHOL),
    "445310": ("Beer, Wine, & Liquor Stores", *ALCOHOL),
    "312200": ("Tobacco Manufacturing", *TOBACCO),
    "424940": ("Tobacco & Tobacco Products (wholesale)", *TOBACCO),
    "713200": ("Gambling Industries", *GAMBLING),
    "721120": ("Casino Hotels", *GAMBLING),
    "522110": ("Commercial Banking", *LENDING),
    "522120": ("Savings Institutions", *LENDING),
    "522130": ("Credit Unions", *LENDING),
    "522190": ("Other Depository Credit Intermediation", *LENDING),
    "522210": ("Credit Card Issuing", *LENDING),
    "522220": ("Sales Financing", *LENDING),
    "522291": ("Consumer Lending", *LENDING),
    "522292": ("Real Estate Credit", *LENDING),
    "524130": ("Reinsurance Carriers", *INSURANCE),
    "524140": ("Direct Life, Health, & Medical Insurance Carriers", *INSURANCE),
    "524150": ("Direct Insurance (except Life, Health, & Medical) Carriers", *INSURANCE),
    "522293": ("International Trade Financing", *FINANCE),
    "522294": ("Secondary Market Financing", *FINANCE),
    "522298": ("All Other Nondepository Credit Intermediation", *FINANCE),
    "522300": ("Activities Related to Credit Intermediation", *FINANCE),
    "523110": ("Investment Banking & Securities Dealing", *FINANCE),
    "523120": ("Securities Brokerage", *FINANCE),
    "523130": ("Commodity Contracts Dealing", *FINANCE),
    "523140": ("Commodity Contracts Brokerage", *FINANCE),
    "523210": ("Securities & Commodity Exchanges", *FINANCE),
    "523900": ("Other Financial Investment Activities", *FINANCE),
    "524210": ("Insurance Agencies & Brokerages", *FINANCE),
    "524290": ("Other Insurance Related Activities", *FINANCE),
}


def read(path):
    """{EIN: ({code: participants}, name)} of one yearly file."""
    codes, names = {}, {}
    with zipfile.ZipFile(path) as archive:
        name = next(n for n in archive.namelist() if n.lower().endswith(".csv"))
        with io.TextIOWrapper(archive.open(name), encoding="latin-1", newline="") as text:
            for row in csv.DictReader(text):
                ein, code = row["SPONS_DFE_EIN"].strip(), row["BUSINESS_CODE"].strip()
                if len(ein) != 9 or not ein.strip("0") or not code:
                    continue
                # Plus one: a plan that reports no participants still names a business.
                codes.setdefault(ein, Counter())[code] += int(row["TOT_PARTCP_BOY_CNT"] or 0) + 1
                names[ein] = " ".join(row["SPONSOR_DFE_NAME"].split())
    return {ein: (count, names[ein]) for ein, count in codes.items()}


def choose(count):
    """[code, "main" or "part"] of an employer, or None when no listed code appears.

    An employer files one code per plan. The code covering most plan members is its
    main business; a prohibited code on a smaller plan is only part of it."""
    main = max(count, key=lambda c: (count[c], c))
    if main in CODES:
        return [main, "main"]
    listed = [c for c in count if c in CODES and CODES[c][1] == "prohibited"]
    return [max(listed, key=lambda c: (count[c], c)), "part"] if listed else None


def main():
    paths = sys.argv[1:]
    if not paths:
        raise SystemExit(__doc__)
    employers = {}
    with ProcessPoolExecutor() as pool:
        for year in pool.map(read, paths):
            employers.update(year)
    kept = {}
    for ein, (count, name) in sorted(employers.items()):
        found = choose(count) if count.total() >= MIN_MEMBERS else None
        if found:
            kept[ein] = [*found, name]
    head = {
        "about": "Employers whose Form 5500 (benefit plan report) gives an industry code for alcohol, tobacco, gambling, "
                 "lending, insurance or finance. Keyed by EIN: [code, main or part, name as filed]. The employer picks its "
                 "own code. Employers with under 100 plan members are left out. It can only make the screen stricter; an employer that is not listed is not cleared.",
        "source": {
            "title": "US Department of Labor, Form 5500 datasets",
            "url": "https://www.dol.gov/agencies/ebsa/about-ebsa/our-activities/public-disclosure/foia/form-5500-datasets",
            "files": [Path(p).name for p in paths],
        },
        "codes": {
            code: {k: v for k, v in zip(("title", "classification", "clause", "reason"), entry) if v} | {"status": "proposed"}
            for code, entry in CODES.items()
        },
    }
    lines = ",\n".join(f"  {json.dumps(k)}: {json.dumps(v)}" for k, v in kept.items())
    text = json.dumps(head, indent=1, ensure_ascii=False)[:-2] + ',\n "employers": {\n' + lines + "\n }\n}\n"
    json.loads(text)
    OUT.write_text(text, encoding="utf-8")
    print(len(employers), "employers read,", len(kept), "kept,", round(len(text) / 1024), "KB")


if __name__ == "__main__":
    main()
