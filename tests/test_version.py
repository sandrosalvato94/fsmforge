import tomllib
from pathlib import Path

import fsmforge

PYPROJECT = Path(__file__).parent.parent / "pyproject.toml"


def test_version_matches_pyproject():
    with PYPROJECT.open("rb") as file:
        project = tomllib.load(file)["project"]

    assert fsmforge.__version__ == project["version"]
