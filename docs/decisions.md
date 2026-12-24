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
| D-078 | 2026-12-24 | Replaces D-006: `README.md` presents the project to those who find it on GitHub. It opens with what fsmforge does, a picture of the graphical interface, the reasons to use it and a quick start; behavior, formats and development follow. It is in English and does not describe features that do not exist yet. The pictures are in `docs/images/`, for the light and the dark theme. |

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
| D-079 | 2026-12-24 | A release is an annotated tag on `main` named `v` and the version (`v0.1.0`), on the merge commit of the `release/*` branch, which is then merged into `develop` too. Both merges use `--no-ff`. `main` always holds the last release: the README installs from there. |
| D-080 | 2026-12-24 | The changelog of the first release lists only what fsmforge does: changes and fixes to parts that were never released are left out. |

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

## Description of the machine

| ID    | Date       | Decision |
|-------|------------|----------|
| D-036 | 2026-12-24 | A state machine is described in a Python file. The C generator reads only a neutral internal model, filled by the description, so that other formats can be added without changing it. |
| D-037 | 2026-12-24 | A machine is a class derived from `StateMachine`; its states are `State` attributes and a transition is added with `state.to(target, when="condition")`. A state has the name of its attribute; the variable of a `for` loop in the class body does not create another state. |
| D-038 | 2026-12-24 | Transitions are declared one by one, state by state: there are no global transitions and no groups of states. |
| D-039 | 2026-12-24 | The user names the conditions, which can be shared by several transitions. The names of the `startup` and `routine` functions derive from the state. All the functions have the name of the machine as prefix. |
| D-040 | 2026-12-24 | A transition without `when` is always taken. A state can have a transition to itself, which runs its `startup` again. |
| D-041 | 2026-12-24 | Errors in the description stop the generation. The checks on the model report all the errors together; a state defined twice or a transition to a state outside the machine stops before them. An unreachable state is only a warning, because it is normal while the machine is incomplete. |
| D-063 | 2026-12-24 | A machine can also be described in a JSON file, the format that the graphical interface will save; Python remains the format for those who write by hand. `fsmforge generate` reads files with the `.json` extension as JSON and all the others as Python. |
| D-064 | 2026-12-24 | A JSON file holds one machine, with the fields `format` (version of the format, `1`), `name`, `initial` and `states`. The order of the transitions is their priority; a transition without `when` is always taken. |
| D-065 | 2026-12-24 | In a JSON file an unknown, missing or repeated field and a value of the wrong type are errors. Only `when` can be omitted; `initial` is `null` in a machine that has no initial state yet. |
| D-066 | 2026-12-24 | Every state always has its `startup` and `routine` functions, which can be left empty: the descriptions, Python and JSON, no longer have the options to choose them. Replaces D-042, whose meaning of the two functions remains valid, and D-055: `do_nothing` is used only by the dummy state `NONE`. |

## Behavior of the machine

| ID    | Date       | Decision |
|-------|------------|----------|
| D-042 | 2026-12-24 | Each state has two optional functions: `startup`, run once when the state is entered, and `routine`, run at every cycle. |
| D-043 | 2026-12-24 | In a cycle the conditions of the current state are evaluated first, then the `routine` of the resulting state is run. At most one transition is taken per cycle. |
| D-044 | 2026-12-24 | The conditions of a state are evaluated in the order of the description and the first true one wins. The generated comments show the order of evaluation. |
| D-045 | 2026-12-24 | The machine starts from a dummy state, `NONE`, added by the generator, whose only transition is always taken and leads to the initial state: the first `startup` runs through the normal mechanism, without an initialization function. |

## Generated C code

| ID    | Date       | Decision |
|-------|------------|----------|
| D-046 | 2026-12-24 | The functions written by the user (conditions, `startup`, `routine`) have no parameters. Each machine has a single instance and its current state is a `static` variable of the generated file. |
| D-047 | 2026-12-24 | The generated `.h` and `.c` files are rewritten at every generation. The file with the user functions is created with empty bodies only if it does not exist and is never modified afterwards. |
| D-048 | 2026-12-24 | The transition table is a matrix with the same number of transitions for every state. Unused entries hold `always_false` and lead to the state itself; unconditional transitions use `always_true`. |
| D-049 | 2026-12-24 | The number of transitions per state is computed by the generator as the maximum over all the states and is a `#define` in the generated code. |
| D-050 | 2026-12-24 | The generated code is C99. |
| D-052 | 2026-12-24 | For a machine `Motor` the generated files are `motor_fsm.h` and `motor_fsm.c`, the public functions `motor_fsm_run()` (one cycle) and `motor_fsm_get_state()`. Enum constants and macros have the prefix `MOTOR_FSM_`. The user functions have only the name of the machine as prefix (`motor_is_overcurrent()`, `motor_running_routine()`). |
| D-053 | 2026-12-24 | The file with the user functions is `motor_fsm_user.c`. It is created with the conditions, which return `false`, followed by the functions of the states. |
| D-054 | 2026-12-24 | Each state has one descriptor with, in this order, the state itself, `startup`, `routine` and its transition table; a transition holds the target first, then the condition. The current state is a pointer to its descriptor. |
| D-055 | 2026-12-24 | A `startup` or `routine` that a state does not have is replaced by an empty function, `do_nothing`: the generated code has no null pointers to check. |
| D-056 | 2026-12-24 | The generated C is tested in three ways: the text of a complete example is compared with expected files; GCC or Clang must accept it without warnings; test machines are compiled and executed to check the sequence of the calls. Executables are created only in CI or with `FSMFORGE_RUN_C=1`, because antivirus programs often stop new unsigned executables. |

## Command line

| ID    | Date       | Decision |
|-------|------------|----------|
| D-051 | 2026-12-24 | The generator is run with a dedicated command, `fsmforge <description> --output <directory>`, written with `argparse`. |
| D-057 | 2026-12-24 | `--output` receives all the files. The optional `--user-output` moves the file with the user functions to another directory. Missing directories are created. |
| D-058 | 2026-12-24 | All the machines defined in the description are generated; the imported ones are not. If any of them has an error, no file is written and the exit status is not zero. |
| D-059 | 2026-12-24 | A generated file whose content does not change is not rewritten, so that it keeps its date and is not compiled again. Generated files always have LF line endings. |
| D-060 | 2026-12-24 | If the file with the user functions exists, the command lists the functions whose name does not appear in it. It is only a help: the linker reports the functions that are really missing. |
| D-061 | 2026-12-24 | `python -m fsmforge` is equivalent to the `fsmforge` command. |
| D-062 | 2026-12-24 | Replaces D-051: the command has subcommands, because it will no longer have a single purpose. The generator is run with `fsmforge generate <description> --output <directory>`, still written with `argparse`. |

## Graphical interface

| ID    | Date       | Decision |
|-------|------------|----------|
| D-067 | 2026-12-24 | `fsmforge gui [file.json]` opens a page in the browser that edits one JSON file, without drag and drop. A file that does not exist is created at the first save. `--no-browser` only prints the address. |
| D-068 | 2026-12-24 | The page is served by Flask, the first dependency of the package, always installed; the JavaScript has no framework and no build step. The checks on the machine remain in Python. |
| D-069 | 2026-12-24 | The server listens only on `127.0.0.1`, on a free port. It refuses unknown host names and, for the requests that check or save, other origins and a missing or wrong token, which is random and changes at every start. |
| D-070 | 2026-12-24 | The page only edits and saves the description: the C code is generated with `fsmforge generate`, whose command is shown ready to be copied. |
| D-071 | 2026-12-24 | Saving is explicit and always possible, even if the machine has errors. Only a state without a name or with the name of another state is refused, because the transitions refer to the states by name. |
| D-072 | 2026-12-24 | A file changed by another program after the page read it is overwritten only after a confirmation. |
| D-073 | 2026-12-24 | Removing a state also removes the transitions from and to it, after a confirmation that lists them. |
| D-074 | 2026-12-24 | Renaming a state or the machine shows the C names to be changed by hand, because the file with the user functions is never modified. |
| D-075 | 2026-12-24 | The machine is drawn as a metro map, updated at every change: the states are the stops of an oval, each one with its own color, and the transitions are lines with the color of the state they leave. |
| D-076 | 2026-12-24 | The page is tested with Playwright, a development dependency, in the installed Microsoft Edge. Without Edge these tests are skipped, except in CI. |
| D-077 | 2026-12-24 | The whole project is only in English, including the graphical interface. |

## Deferred

| Topic | Note |
|-------|------|
| Package release | Probably on PyPI; 0.1.0 is released only on GitHub. |
| Minimum coverage threshold | To be considered when there is enough code to choose a meaningful value. |

## Open

None at the moment.
