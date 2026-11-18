"""Documents valid on a question's answer date."""

from croer.data.eval_set import family, valid_docs

DOCS = [
    {"doc_id": "c_uzp_original", "version_id": "original", "doc_type": "guidelines",
     "valid_from": "2024-06-06", "valid_to": "2024-07-15"},
    {"doc_id": "c_uzp_amend1", "version_id": "amend1", "doc_type": "guidelines",
     "valid_from": "2024-07-15", "valid_to": "2025-01-30"},
    {"doc_id": "c_annex3_amend2", "version_id": "amend2", "doc_type": "annex",
     "valid_from": "2022-05-11", "valid_to": "2022-09-27"},
    {"doc_id": "c_notice_1", "version_id": "original", "doc_type": "notice",
     "valid_from": "2024-07-01", "valid_to": None},
    {"doc_id": "c_notice_2", "version_id": "original", "doc_type": "notice",
     "valid_from": "2024-08-01", "valid_to": None},
]


def test_family_strips_version():
    assert family(DOCS[1]) == "c_uzp"
    assert family({"doc_id": "x_uzp_amend1_corr", "version_id": "amend1_corr"}) == "x_uzp"


def test_exact_version_and_notices_up_to_date():
    ids, status, missing = valid_docs(DOCS[:2] + DOCS[3:], "2024-07-20")
    assert status == "exact" and missing == []
    assert set(ids) == {"c_uzp_amend1", "c_notice_1"}


def test_version_boundary_is_exclusive_at_valid_to():
    ids, _, _ = valid_docs(DOCS[:2], "2024-07-15")
    assert ids == ["c_uzp_amend1"]


def test_later_version_only_when_valid_version_missing():
    ids, status, missing = valid_docs([DOCS[2]], "2022-04-21")
    assert ids == ["c_annex3_amend2"] and status == "later_version_only"
    assert missing == ["c_annex3"]


def test_no_date():
    assert valid_docs(DOCS, None) == ([], "no_date", [])


def test_reconstructed_version_is_used_and_labelled():
    docs = [DOCS[2], {"doc_id": "c_annex3_amend1_reconstructed", "version_id":
                      "amend1_reconstructed", "doc_type": "annex", "valid_from": "2022-04-20",
                      "valid_to": "2022-05-11", "reconstructed_from_markup": True,
                      "reconstruction_confidence": "exact"}]
    ids, status, missing = valid_docs(docs, "2022-04-21")
    assert ids == ["c_annex3_amend1_reconstructed"] and status == "reconstructed_exact"
    assert missing == []
