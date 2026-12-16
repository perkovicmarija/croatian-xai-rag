import pytest

from croer.data import scenarios as S


def test_split_questions_refuses_test():
    with pytest.raises(SystemExit):
        S.split_questions(["train", "test"])


def test_split_questions_train_validation_disjoint_from_test(tmp_path, monkeypatch):
    sp = tmp_path / "splits.json"
    sp.write_text('{"questions": {"a:1": "train", "a:2": "validation", "a:3": "test",'
                  ' "a:4": {"split": "train"}}}')
    monkeypatch.setattr(S, "SPLITS_DIR", tmp_path)
    assert S.split_questions(["train", "validation"]) == ["a:1", "a:2", "a:4"]


def test_split_questions_test_only_with_flag_and_alone(tmp_path, monkeypatch):
    sp = tmp_path / "splits.json"
    sp.write_text('{"questions": {"a:1": "train", "a:3": "test", "a:5": "test"}}')
    monkeypatch.setattr(S, "SPLITS_DIR", tmp_path)
    with pytest.raises(SystemExit):
        S.split_questions(["test"])
    with pytest.raises(SystemExit):
        S.split_questions(["train", "test"], allow_test=True)
    assert S.split_questions(["test"], allow_test=True) == ["a:3", "a:5"]
