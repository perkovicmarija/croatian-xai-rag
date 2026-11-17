"""Source provenance shared by all NPOO KI parsers (one place to fill in later)."""

from __future__ import annotations

# Call page on fondovieu.gov.hr (from the footer of the page saved on 2026-11-17).
NPOO_KI_SOURCE_URL: str | None = "https://fondovieu.gov.hr/pozivi/2"
NPOO_KI_SOURCE_URL_NOTE: str | None = (
    "TODO: add the link to the call page on fondovieu.gov.hr"
    if NPOO_KI_SOURCE_URL is None
    else None
)

# All NPOO KI raw files were downloaded / copied by hand on this date (confirmed by Marija).
NPOO_KI_RETRIEVED_AT = "2026-11-12"


# Calls with raw data in data/raw/<key>/ (docs/data_sources.md, docs/call_timelines.md).
CALLS: dict[str, dict[str, str]] = {
    "npoo_ki": {
        "call_code": "NPOO.C1.1.2.R2-I5.01",
        "source_url": "https://fondovieu.gov.hr/pozivi/2",
    },
    "npoo_tranzicija_2022": {
        "call_code": "NPOO.C1.1.1.R4-I1.01",
        "source_url": "https://fondovieu.gov.hr/pozivi/13",
    },
    "npoo_tranzicija_2024": {
        "call_code": "NPOO.C1.1.1.R4-I1.02",
        "source_url": "https://fondovieu.gov.hr/pozivi/108",
    },
}
# Call pages saved as PDF (data/raw/<key>/notices/poziv_stranica.pdf) on this date.
CALL_PAGE_PDF_RETRIEVED_AT = "2026-11-17"
