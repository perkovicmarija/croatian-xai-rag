"""Source provenance shared by all NPOO KI parsers (one place to fill in later)."""

from __future__ import annotations

# Link to the call page on fondovieu.gov.hr; not known yet (Marija will send it).
NPOO_KI_SOURCE_URL: str | None = None
NPOO_KI_SOURCE_URL_NOTE: str | None = (
    "TODO: add the link to the call page on fondovieu.gov.hr"
    if NPOO_KI_SOURCE_URL is None
    else None
)

# All NPOO KI raw files were downloaded / copied by hand on this date (confirmed by Marija).
NPOO_KI_RETRIEVED_AT = "2026-11-12"
