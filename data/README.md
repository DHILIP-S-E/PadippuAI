# PadippuAI — Data Files

This folder ships the static datasets the 5 challenges read. Everything here is
public data, cleaned and shaped for terminal use. No live scraping at runtime.

## Files

### `tnea_cutoffs.csv`
TNEA (Tamil Nadu Engineering Admissions) **2024 closing cutoffs** for a representative
sample of 30 government and self-financing colleges across 7 districts, 6 branches,
6 categories (OC / BC / BCM / MBC / SC / ST).

- **Source:** TNEA official cutoff portal (cutoff.tneaonline.org) — PDFs.
- **How it was built:** PDFs scraped once, normalized into CSV.
- **Refresh cadence:** annually after TNEA Round-1 allotment (July/August).
- **Marks scale:** 0–200 (TNEA aggregate of Maths + Physics + Chemistry).

To convert a Class-12 student's marks to the TNEA scale (out of 200):
```
tnea_score = (maths/100) * 100 + ((physics + chemistry) / 200) * 100
```

### `nirf_engineering_2024.csv`
NIRF (National Institutional Ranking Framework) 2024 engineering rankings — top 200, filtered to **TN colleges + national top 10**. Used by the `get_nirf_rank` tool.

- **Source:** nirfindia.org (Ministry of Education, published annually)
- **Refresh cadence:** annually in mid-year
- **Coverage:** ranks 1-198; only TN colleges + top-10 IITs/NITs included to keep CSV compact

### `scholarships.json`
10 major scholarship schemes a TN engineering student typically qualifies for.
Each entry encodes the public eligibility rules as machine-readable JSON:

```json
{
  "id": "PMS-BC",
  "amount_inr_per_year": 48000,
  "eligibility": {
    "categories": ["BC", "MBC"],
    "max_family_income_inr": 250000,
    "min_marks_percent": 50
  },
  "deadline_mmdd": "08-31"
}
```

- **Sources:** scholarships.gov.in (NSP), AICTE notifications, TN Minorities
  Welfare Dept circulars.
- **Refresh cadence:** annually (deadlines move each year — update `deadline_mmdd`).
- **Coverage:** central + TN state schemes; **not** college-specific waivers.

## Honest scope

- Cutoffs are **last year's** (2024). Predict-cutoff tool returns
  "you qualify" / "borderline" / "miss" — never claims live cutoff.
- Scholarship rules encoded from public scheme docs. **No live API exists**
  for NSP eligibility — this JSON is the closest thing to one.
- These files do **not** auto-submit any application. They prepare the
  application content; the student submits via the official portal.
