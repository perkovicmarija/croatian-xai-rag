"""Tests for the raw-data manifest with provenance metadata."""

from croer.data.manifest import (
    NEW_FILE_NOTE,
    ManifestEntry,
    diff,
    read_manifest,
    refresh,
    scan,
    write_manifest,
)


def test_metadata_round_trip_and_refresh_keeps_it(tmp_path):
    raw = tmp_path / "raw"
    (raw / "c" / "qa").mkdir(parents=True)
    (raw / "c" / "qa" / "a.pdf").write_bytes(b"A")
    man = tmp_path / "manifest.tsv"
    [a] = scan(raw)
    write_manifest(
        [ManifestEntry(a.path, a.size_bytes, a.sha256, {"call": "X", "version": "amend1"})], man
    )

    (raw / "c" / "qa" / "b.pdf").write_bytes(b"B")
    refreshed = refresh(scan(raw), read_manifest(man))
    write_manifest(refreshed, man)
    by_path = {e.path: e.meta for e in read_manifest(man)}
    assert by_path["c/qa/a.pdf"]["version"] == "amend1"
    assert by_path["c/qa/b.pdf"]["notes"] == NEW_FILE_NOTE
    assert diff(read_manifest(man), scan(raw)) == []


def test_metadata_does_not_affect_the_check():
    a = ManifestEntry("p", 1, "h", {"call": "X"})
    assert diff([a], [ManifestEntry("p", 1, "h")]) == []
    assert diff([a], [ManifestEntry("p", 1, "other")]) == ["changed: p"]


def test_legacy_three_column_manifest_is_read(tmp_path):
    man = tmp_path / "m.tsv"
    man.write_text("path\tsize_bytes\tsha256\np\t1\th\n", encoding="utf-8")
    assert read_manifest(man) == [ManifestEntry("p", 1, "h")]
