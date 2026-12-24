"""Command line: writes the C files of the machines and starts the graphical interface."""

import argparse
import json
import re
import runpy
import sys
import traceback
from pathlib import Path

from fsmforge.cgen import generate_header, generate_source, generate_user_source, user_functions
from fsmforge.checks import find_errors, find_warnings
from fsmforge.description import DescriptionError, StateMachine, build_model
from fsmforge.jsonfile import parse_machine
from fsmforge.model import MachineModel

# Name given to the description while it runs: it tells the machines defined there from
# the imported ones
MODULE_NAME = "fsmforge_description"


class CommandError(Exception):
    """The command cannot continue. It holds one message for each problem."""

    def __init__(self, *messages):
        super().__init__(*messages)
        self.messages = messages


def main(arguments=None):
    """Run the command and return its exit status."""
    options = _parse_arguments(arguments)
    try:
        options.run(options)
    except CommandError as error:
        for message in error.messages:
            print(f"error: {message}", file=sys.stderr)
        return 1
    except OSError as error:
        print(f"error: {error}", file=sys.stderr)
        return 1
    return 0


def _parse_arguments(arguments):
    parser = argparse.ArgumentParser(
        prog="fsmforge", description="C code generator for finite state machines."
    )
    commands = parser.add_subparsers(title="commands", metavar="COMMAND", required=True)

    generate = commands.add_parser(
        "generate",
        help="generate the C code of the state machines in a file",
        description="Generate the C code of the state machines in a file.",
    )
    generate.set_defaults(run=_generate)
    generate.add_argument(
        "description",
        type=Path,
        help="Python file that describes one or more state machines, or JSON file (.json) that "
        "describes one",
    )
    generate.add_argument(
        "--output", type=Path, required=True, metavar="DIR", help="directory of the generated files"
    )
    generate.add_argument(
        "--user-output",
        type=Path,
        metavar="DIR",
        help="directory of the files with your functions, created only if they do not exist "
        "(default: the same as --output)",
    )

    gui = commands.add_parser(
        "gui",
        help="edit a state machine in the browser",
        description="Edit the JSON file of a state machine in the browser.",
    )
    gui.set_defaults(run=_gui)
    gui.add_argument(
        "file",
        type=Path,
        nargs="?",
        help="JSON file of the machine; if it does not exist, it is created when you save",
    )
    gui.add_argument(
        "--no-browser", action="store_true", help="print the address without opening the browser"
    )
    return parser.parse_args(arguments)


def _generate(options):
    models = _load_models(options.description)
    for model in models:
        for message in find_warnings(model):
            print(f"warning: {model.name}: {message}", file=sys.stderr, flush=True)
    for model in models:
        _write_machine(model, options.output, options.user_output or options.output)


def _gui(options):
    # Imported here because only this command needs Flask, which is slow to load
    from fsmforge.gui import Document, serve

    path = options.file
    if path is None:
        document = Document(MachineModel("machine", ()))
    elif path.suffix.lower() != ".json":
        raise CommandError(f"{path}: only JSON files (.json) can be edited")
    elif path.exists():
        content = path.read_bytes()
        machine = _read_json(path)
        names = [state.name for state in machine.states]
        repeated = [name for name in dict.fromkeys(names) if names.count(name) > 1]
        if repeated:
            # The page finds the states by name
            raise CommandError(
                *(f"{path}: state '{name}': defined more than once" for name in repeated)
            )
        document = Document(machine, path, content)
    else:
        document = Document(MachineModel(path.stem, ()), path)
    serve(document, open_browser=not options.no_browser)


def _load_models(path):
    """Return the models of all the machines in a file, if none of them has errors."""
    if not path.is_file():
        raise CommandError(f"{path}: file not found")
    if path.suffix.lower() == ".json":
        models, errors = [_read_json(path)], []
    else:
        models, errors = _build_models(path)
    for model in models:
        errors += [f"{model.name}: {message}" for message in find_errors(model)]
    if errors:
        raise CommandError(*errors)
    return models


def _read_json(path):
    """Return the model of the machine in a JSON file."""
    try:
        # Some Windows editors add a byte order mark: "utf-8-sig" ignores it
        return parse_machine(path.read_text(encoding="utf-8-sig"))
    except json.JSONDecodeError as error:
        raise CommandError(f"{path}, line {error.lineno}: {error.msg}") from error
    except UnicodeDecodeError as error:
        raise CommandError(f"{path}: not a UTF-8 file") from error
    except DescriptionError as error:
        raise CommandError(*(f"{path}: {line}" for line in str(error).splitlines())) from error


def _build_models(path):
    """Return the models of the machines in a Python file and the errors found."""
    machines = _run_description(path)
    if not machines:
        raise CommandError(f"{path}: no state machine found")

    models = []
    errors = []
    for machine in machines:
        try:
            model = build_model(machine)
        except DescriptionError as error:
            errors += [f"{machine.__name__}: {line}" for line in str(error).splitlines()]
            continue
        if model.name in [other.name for other in models]:
            errors.append(f"{model.name}: more than one machine with this C name")
        models.append(model)
    return models, errors


def _run_description(path):
    """Run a description and return the machines it defines, in order."""
    # As when Python runs a file: it can import the modules next to it
    sys.path.insert(0, str(path.resolve().parent))
    try:
        variables = runpy.run_path(str(path), run_name=MODULE_NAME)
    except Exception as error:
        raise CommandError(_describe_exception(path, error)) from error
    finally:
        sys.path.pop(0)

    machines = [
        value
        for value in variables.values()
        if isinstance(value, type)
        and issubclass(value, StateMachine)
        and value.__module__ == MODULE_NAME
    ]
    return list(dict.fromkeys(machines))


def _describe_exception(path, error):
    """Return a message with the line of the description that caused an exception."""
    if isinstance(error, SyntaxError) and error.filename == str(path):
        return f"{path}, line {error.lineno}: {error.msg}"
    lines = [
        frame.lineno
        for frame in traceback.extract_tb(error.__traceback__)
        if frame.filename == str(path)
    ]
    place = f"{path}, line {lines[-1]}" if lines else str(path)
    if isinstance(error, DescriptionError):
        return f"{place}: {error}"
    return f"{place}: {type(error).__name__}: {error}"


def _write_machine(model, output, user_output):
    output.mkdir(parents=True, exist_ok=True)
    user_output.mkdir(parents=True, exist_ok=True)
    _write_generated(output / f"{model.name}_fsm.h", generate_header(model))
    _write_generated(output / f"{model.name}_fsm.c", generate_source(model))
    _write_user_source(user_output / f"{model.name}_fsm_user.c", model)


def _write_generated(path, text):
    """Write a generated file, unless it is already up to date.

    An unchanged file keeps its date, so that it is not compiled again.
    """
    content = text.encode()
    if not path.exists():
        result = "created"
    elif path.read_bytes() == content:
        result = "unchanged"
    else:
        result = "updated"
    if result != "unchanged":
        path.write_bytes(content)
    print(f"{path.name}: {result}")


def _write_user_source(path, model):
    """Create the file of the user, or list the functions that it does not contain."""
    try:
        # Mode "x" fails if the file exists: the code of the user is never overwritten
        with path.open("xb") as file:
            file.write(generate_user_source(model).encode())
    except FileExistsError:
        text = path.read_text(encoding="utf-8", errors="replace")
        missing = [
            f"{kind} {name}(void)"
            for kind, name in user_functions(model)
            if not re.search(rf"\b{name}\b", text)
        ]
        print(f"{path.name}: kept{', functions to add:' if missing else ''}")
        for function in missing:
            print(f"    {function}")
    else:
        print(f"{path.name}: created")
