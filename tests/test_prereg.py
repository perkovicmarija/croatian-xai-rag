from croer import prereg as P


def test_section_bounds_and_hash(tmp_path):
    f = tmp_path / "d.md"
    f.write_text("# x\n## A\nkeep\n## PRE-REGISTRATION: RQ4 explanations\nline  \nmore\n"
                 "## PRE-REGISTRATION: final test\nother\n", encoding="utf-8")
    s = P.section(P.RQ4_MARK, f)
    assert s == "## PRE-REGISTRATION: RQ4 explanations\nline\nmore\n"
    assert P.section("PRE-REGISTRATION: final test", f) == (
        "## PRE-REGISTRATION: final test\nother\n")
    assert P.section("missing", f) is None
    assert len(P.sha(s)) == 64
