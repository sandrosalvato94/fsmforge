"""Run every check required before a merge: linter, formatting and tests.

Files are never modified. All the checks run even if one of them fails.
"""

import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

CHECKS = {
    "linter": ["-m", "ruff", "check"],
    "formatting": ["-m", "ruff", "format", "--check"],
    "tests": ["scripts/run_tests.py"],
}


def main():
    failed = []
    for name, arguments in CHECKS.items():
        print(f"--- {name}", flush=True)
        if subprocess.run([sys.executable, *arguments], cwd=ROOT, check=False).returncode != 0:
            failed.append(name)

    if failed:
        sys.exit(f"FAILED: {', '.join(failed)}")
    print("All checks passed")


if __name__ == "__main__":
    main()
