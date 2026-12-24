import json
import re
import runpy
import sys
from importlib.metadata import entry_points
from pathlib import Path

import pytest

from fsmforge.cli import main
from fsmforge.jsonfile import format_machine, parse_machine

ROOT = Path(__file__).parent.parent
DATA = Path(__file__).parent / "data"

IMPORT = "from fsmforge import State, StateMachine\n"
MOTOR = f"""{IMPORT}
class Motor(StateMachine):
    idle = State(initial=True)
    running = State(routine=True)
    idle.to(running, when="is_start_requested")
"""
SERVICE = """    service = State(startup=True)
    running.to(service, when="is_service_requested")
"""


@pytest.fixture
def run(tmp_path, capsys, monkeypatch):
    """Run the command on the text of a description, in an empty directory."""
    monkeypatch.chdir(tmp_path)

    def run_(text, *arguments):
        Path("motor.py").write_text(text, encoding="utf-8")
        status = main(["generate", "motor.py", "--output", "out", *arguments])
        captured = capsys.readouterr()
        return status, captured.out.splitlines(), captured.err.splitlines()

    return run_


def files(directory="."):
    return sorted(path.name for path in Path(directory).rglob("*.[ch]"))


def test_example_of_the_readme(run):
    readme = (ROOT / "README.md").read_text(encoding="utf-8")
    example = re.search(r"```python\n(.*?)```", readme, re.DOTALL)[1]
    assert run(example) == (
        0,
        ["motor_fsm.h: created", "motor_fsm.c: created", "motor_fsm_user.c: created"],
        [],
    )
    assert files("out") == ["motor_fsm.c", "motor_fsm.h", "motor_fsm_user.c"]
    for name in files("out"):
        assert (Path("out") / name).read_bytes() == (DATA / name).read_bytes()


def test_unchanged_files_are_not_rewritten(run, monkeypatch):
    run(MOTOR)
    monkeypatch.setattr(Path, "write_bytes", lambda *_: pytest.fail("file rewritten"))
    status, output, _ = run(MOTOR)
    assert status == 0
    assert output == ["motor_fsm.h: unchanged", "motor_fsm.c: unchanged", "motor_fsm_user.c: kept"]


def test_user_file_is_kept_and_missing_functions_are_listed(run):
    run(MOTOR)
    user_file = Path("out/motor_fsm_user.c")
    # Not valid UTF-8: old sources can have any encoding
    content = user_file.read_bytes() + b"/* velocit\xe0 */\r\n"
    user_file.write_bytes(content)

    status, output, _ = run(MOTOR + SERVICE)
    assert status == 0
    assert output == [
        "motor_fsm.h: updated",
        "motor_fsm.c: updated",
        "motor_fsm_user.c: kept, functions to add:",
        "    bool motor_is_service_requested(void)",
        "    void motor_service_startup(void)",
    ]
    assert user_file.read_bytes() == content


def test_separate_directory_for_the_user_file(run):
    assert run(MOTOR, "--user-output", "src/app")[0] == 0
    assert files("out") == ["motor_fsm.c", "motor_fsm.h"]
    assert files("src/app") == ["motor_fsm_user.c"]


def test_warning(run):
    status, _, errors = run(MOTOR + "    service = State()\n")
    assert status == 0
    assert errors == [
        "warning: motor: state 'service': not reachable from the initial state",
    ]


def test_all_the_machines_of_the_file_except_the_imported_ones(run):
    Path("pump.py").write_text(MOTOR.replace("Motor", "Pump"), encoding="utf-8")
    text = "from pump import Pump\n" + MOTOR + MOTOR.replace("Motor", "FanControl")
    assert run(text + "Alias = Motor\n")[0] == 0
    assert files() == [
        "fan_control_fsm.c",
        "fan_control_fsm.h",
        "fan_control_fsm_user.c",
        "motor_fsm.c",
        "motor_fsm.h",
        "motor_fsm_user.c",
    ]


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("", ["motor.py: no state machine found"]),
        ("x = (\n", ["motor.py, line 1: '(' was never closed"]),
        (
            MOTOR + "    idle.to(runing)\n",
            ["motor.py, line 7: NameError: name 'runing' is not defined"],
        ),
        (
            MOTOR + "    idle = State()\n",
            ["motor.py, line 7: state 'idle': defined more than once"],
        ),
        ("import missing_module\n", ["motor.py, line 1: ModuleNotFoundError: "]),
        (
            MOTOR + "    idle.to(State())\n    idle.to(State())\n",
            ["Motor: state 'idle': a transition leads to a state that is not an attribute"] * 2,
        ),
        (
            MOTOR + MOTOR.replace("Motor", "MOTOR"),
            ["motor: more than one machine with this C name"],
        ),
        # The first machine is correct, but nothing is written
        (
            MOTOR
            + MOTOR.replace("Motor", "Pump").replace("initial=True", "").replace("is_", "is "),
            [
                "pump: no initial state",
                "pump: state 'idle': condition 'is start_requested': not a valid C name",
            ],
        ),
    ],
)
def test_errors(run, text, expected):
    status, output, errors = run(text)
    assert status == 1
    assert output == []
    assert len(errors) == len(expected)
    for error, message in zip(errors, expected, strict=True):
        assert error.startswith(f"error: {message}")
    assert files() == []


@pytest.fixture
def run_json(tmp_path, capsys, monkeypatch):
    """Run the command on the content of a JSON file, in an empty directory."""
    monkeypatch.chdir(tmp_path)

    def run_(content, name="motor.json"):
        Path(name).write_bytes(content)
        status = main(["generate", name, "--output", "out"])
        captured = capsys.readouterr()
        return status, captured.out.splitlines(), captured.err.splitlines()

    return run_


def json_example():
    readme = (ROOT / "README.md").read_text(encoding="utf-8")
    return re.search(r"```json\n(.*?)```", readme, re.DOTALL)[1]


@pytest.mark.parametrize("name", ["motor.json", "MOTOR.JSON"])
@pytest.mark.parametrize("start", [b"", b"\xef\xbb\xbf"], ids=["plain", "byte order mark"])
def test_json_example_of_the_readme(run_json, name, start):
    status, _, errors = run_json(start + json_example().encode(), name)
    assert (status, errors) == (0, [])
    assert files("out") == ["motor_fsm.c", "motor_fsm.h", "motor_fsm_user.c"]
    for file_name in files("out"):
        assert (Path("out") / file_name).read_bytes() == (DATA / file_name).read_bytes()


def test_json_example_is_written_as_the_program_does():
    assert format_machine(parse_machine(json_example())) == json_example()


@pytest.mark.parametrize(
    ("content", "expected"),
    [
        (b"", ["motor.json, line 1: Expecting value"]),
        (b'{\n  "format": 1,\n}', ["motor.json, line "]),
        (b'{"name": "velocit\xe0"}', ["motor.json: not a UTF-8 file"]),
        # Errors in the structure: all of them, each with the name of the file
        (
            b'{"format": 1, "name": "motor", "states": [{}]}',
            ["motor.json: machine: missing field 'initial'"]
            + ["motor.json: states[0]: missing field "] * 4,
        ),
        # Errors in the machine: the same checks of the Python descriptions
        (
            json.dumps(
                {
                    "format": 1,
                    "name": "motor",
                    "initial": None,
                    "states": [
                        {
                            "name": "idle",
                            "startup": False,
                            "routine": False,
                            "transitions": [{"target": "running"}],
                        }
                    ],
                }
            ).encode(),
            [
                "motor: no initial state",
                "motor: state 'idle': a transition leads to 'running', which does not exist",
            ],
        ),
    ],
)
def test_json_errors(run_json, content, expected):
    status, output, errors = run_json(content)
    assert status == 1
    assert output == []
    assert len(errors) == len(expected)
    for error, message in zip(errors, expected, strict=True):
        assert error.startswith(f"error: {message}")
    assert files() == []


def test_missing_description(capsys):
    assert main(["generate", "missing.py", "--output", "out"]) == 1
    assert capsys.readouterr().err == "error: missing.py: file not found\n"


def test_output_that_is_not_a_directory(run):
    Path("out").write_text("", encoding="utf-8")
    status, _, errors = run(MOTOR)
    assert status == 1
    assert len(errors) == 1
    assert errors[0].startswith("error: ")


@pytest.mark.parametrize(
    ("arguments", "expected"),
    [
        ([], "the following arguments are required: COMMAND"),
        (["generate", "motor.py"], "the following arguments are required: --output"),
        # The syntax without the subcommand
        (["motor.py", "--output", "out"], "invalid choice: 'motor.py'"),
    ],
)
def test_wrong_arguments(capsys, arguments, expected):
    with pytest.raises(SystemExit) as exit_info:
        main(arguments)
    assert exit_info.value.code == 2
    assert expected in capsys.readouterr().err


def test_help(capsys):
    with pytest.raises(SystemExit) as exit_info:
        main(["generate", "--help"])
    assert exit_info.value.code == 0
    assert "Generate the C code of the state machines in a file." in capsys.readouterr().out


def test_command_and_module(monkeypatch, capsys):
    (command,) = entry_points(group="console_scripts", name="fsmforge")
    assert command.load() is main

    monkeypatch.setattr(sys, "argv", ["fsmforge", "generate", "missing.py", "--output", "out"])
    with pytest.raises(SystemExit) as exit_info:
        runpy.run_module("fsmforge", run_name="__main__")
    assert exit_info.value.code == 1
    assert "file not found" in capsys.readouterr().err
