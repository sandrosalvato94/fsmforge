# Decisions

Each decision has a unique, progressive ID assigned in chronological order across
the whole document. A decision stays valid until a later entry explicitly replaces it.

The working rules that follow from these decisions are stated in
[workflow.md](workflow.md).

## Process and documentation

| ID    | Date       | Decision |
|-------|------------|----------|
| D-001 | 2026-12-23 | The working rules live in `docs/workflow.md`, a versioned, tool-neutral document in English. Any tool-specific pointer to it stays local and unversioned, excluded through `.git/info/exclude`. |
| D-002 | 2026-12-23 | `docs/decisions.md` uses one table per topic with the columns ID, Date and Decision. IDs follow a single progressive numbering and dates use the ISO format (YYYY-MM-DD). |
| D-003 | 2026-12-23 | Updates to `docs/decisions.md` travel with the `feature/*` branch that puts the decision into practice. |
| D-004 | 2026-12-23 | New files are written to the working tree and reviewed there by the project owner. Commits, merges and pushes are made only after approval. |

## Project

| ID    | Date       | Decision |
|-------|------------|----------|
| D-005 | 2026-12-23 | The project is named `fsmforge`. The same name is used for the repository, the distribution and the import package (`src/fsmforge/`). |
| D-006 | 2026-12-23 | `README.md` is essential and in English: description, status, development setup and tests, links to `docs/`, license. It does not describe features that do not exist yet. |
| D-034 | 2026-12-23 | The project description, used in `pyproject.toml` and on GitHub, is `C code generator for finite state machines`. |
| D-035 | 2026-12-23 | The GitHub repository is public. |

## Git

| ID    | Date       | Decision |
|-------|------------|----------|
| D-007 | 2026-12-23 | The repository follows GitFlow: `main`, `develop` (default branch on GitHub), `feature/*`, `release/*`, `hotfix/*`. |
| D-008 | 2026-12-23 | The root commit is made on `main` and contains only `.gitattributes`, `.gitignore`, `docs/workflow.md` and `docs/decisions.md`; `develop` is created from it. Everything else enters through `feature/*` branches. |
| D-009 | 2026-12-23 | The GitHub repository is created right after the root commit, with `main` and `develop` pushed. |
| D-010 | 2026-12-23 | Commits in this repository use the GitHub no-reply address, set in the local Git configuration of the repository. |
| D-011 | 2026-12-23 | `feature/*` branches stay local. They are merged into `develop` with `--no-ff` after the local checks; `develop` is then pushed, the CI result is verified and the branch is deleted. |
| D-012 | 2026-12-23 | Commit titles follow Conventional Commits, without scope. The types are `feat`, `fix`, `docs`, `test`, `refactor` and `chore`; `!` marks an incompatible change. Merge commits keep the default message of Git. |

## License

| ID    | Date       | Decision |
|-------|------------|----------|
| D-013 | 2026-12-23 | The project is released under the MIT license. The copyright line in `LICENSE` is `Copyright (c) 2026 Alessandro Salvato`. |
| D-014 | 2026-12-23 | The README states that the generated C code is free of any licensing constraint. |

## Versioning

| ID    | Date       | Decision |
|-------|------------|----------|
| D-015 | 2026-12-23 | Versions follow SemVer. The version is written by hand in `pyproject.toml` only; `__version__` reads it at runtime with `importlib.metadata`. |
| D-016 | 2026-12-23 | Between releases `develop` declares the next version with a `.dev0` suffix, starting from `0.1.0.dev0`. The `release/*` branch removes the suffix; after the release `develop` moves to the following version with `.dev0`. |
| D-017 | 2026-12-23 | `CHANGELOG.md` is generated from the commit messages with git-cliff, configured in `pyproject.toml`, in the `release/*` branch and reviewed before the commit. It lists only `feat`, `fix` and incompatible changes. |

## Python environment

| ID    | Date       | Decision |
|-------|------------|----------|
| D-018 | 2026-12-23 | Development uses Python 3.13; the minimum supported version is 3.11. |
| D-019 | 2026-12-23 | The environment uses `venv`, in `.venv`, and `pip`, with `pyproject.toml`. uv, Poetry and Hatch are not used. |
| D-020 | 2026-12-23 | The build backend is setuptools, with `setuptools>=77`, the first version supporting `license = "MIT"`. |
| D-021 | 2026-12-23 | The project uses the `src/` layout: `src/fsmforge/`, `tests/`, `scripts/`, `docs/`. `authors` contains only the name, without email. |
| D-022 | 2026-12-23 | The package is always installed with `pip install .`, never in editable mode. |
| D-023 | 2026-12-23 | Development dependencies are declared in `requirements-dev.txt`, pinned to exact versions (`==`): pytest, pytest-cov, ruff and git-cliff. |

## Code quality

| ID    | Date       | Decision |
|-------|------------|----------|
| D-024 | 2026-12-23 | Tests are run with `scripts/run_tests.py`, which refuses to start outside the virtual environment, deletes `build/`, reinstalls the package and runs pytest. `build/` is deleted because setuptools reuses it and would keep installing modules removed from `src/`. |
| D-025 | 2026-12-23 | `scripts/check.py` runs `ruff check`, `ruff format --check` and `scripts/run_tests.py`. It runs all of them even if one fails and never modifies files. It is run before every merge. |
| D-026 | 2026-12-23 | Ruff is both the linter, with its default rules, and the formatter, with lines up to 100 characters. |
| D-027 | 2026-12-23 | Line and branch coverage is shown at every test run, without a minimum threshold. |
| D-028 | 2026-12-23 | No type checking. |
| D-029 | 2026-12-23 | The first test checks that `fsmforge.__version__` matches the version in `pyproject.toml`, read with `tomllib`. |

## Continuous integration

| ID    | Date       | Decision |
|-------|------------|----------|
| D-030 | 2026-12-23 | GitHub Actions runs `scripts/check.py` on pushes to `develop` and `main`, on Ubuntu and Windows, with Python 3.11 and 3.13. |
| D-031 | 2026-12-23 | The CI workflow has read-only permissions and uses official actions referenced by major tag. |

## Repository files

| ID    | Date       | Decision |
|-------|------------|----------|
| D-032 | 2026-12-23 | Line endings are normalized with `* text=auto eol=lf` in `.gitattributes`: LF in the repository and in the working tree on every platform. |
| D-033 | 2026-12-23 | `.gitignore` is minimal and hand-written: it lists only what the tools in use actually produce. |

## Deferred

| Topic | Note |
|-------|------|
| Package release | Probably on PyPI; to be decided at the first release. |
| Minimum coverage threshold | To be considered when there is enough code to choose a meaningful value. |
| Configuration file | Content and format of the file from which the C code is generated: application design decision. |

## Open

None at the moment.
