from pathlib import Path

import yaml


def test_configs_load():
    for name in ["models", "retrieval", "experiments"]:
        cfg = yaml.safe_load(Path(f"configs/{name}.yaml").read_text(encoding="utf-8"))
        assert cfg, name


def test_package_imports():
    import croer  # noqa: F401
