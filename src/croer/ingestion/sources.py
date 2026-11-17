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
