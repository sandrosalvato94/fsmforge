"""Reinstall fsmforge in the active virtual environment and run the tests.

Arguments are passed on to pytest.
"""

import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def main():
    if sys.prefix == sys.base_prefix:
        sys.exit("error: run this script with the Python of the virtual environment")

    # setuptools reuses build/: modules deleted from src/ would still be installed
    build_dir = ROOT / "build"
    if build_dir.exists():
        shutil.rmtree(build_dir)

    pip = [sys.executable, "-m", "pip", "--disable-pip-version-check"]
    install = subprocess.run([*pip, "install", "--quiet", "."], cwd=ROOT, check=False)
    if install.returncode != 0:
        return install.returncode

    tests = subprocess.run([sys.executable, "-m", "pytest", *sys.argv[1:]], cwd=ROOT, check=False)
    return tests.returncode


if __name__ == "__main__":
    sys.exit(main())
