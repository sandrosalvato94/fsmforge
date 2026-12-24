"""Tests of the generated code made with a C compiler.

By default no executable is created on the development computer, because antivirus
programs often stop new unsigned executables: the code is only checked by the compiler.
The behavior is tested in CI, or where the variable FSMFORGE_RUN_C is set to 1.
"""

import os
import shutil
import subprocess

import pytest
from machines import ALONE, CHAIN, MOTOR

from fsmforge.cgen import generate_header, generate_source, generate_user_source

IN_CI = os.environ.get("CI") == "true"
RUN = IN_CI or os.environ.get("FSMFORGE_RUN_C") == "1"
COMPILER = next(filter(None, map(shutil.which, ("gcc", "clang"))), None)
FLAGS = ["-std=c99", "-Wall", "-Wextra", "-Wpedantic", "-Wconversion", "-Wshadow", "-Werror"]

# In CI a missing compiler must be an error, not a silent skip
pytestmark = pytest.mark.skipif(
    COMPILER is None and not IN_CI, reason="no C compiler (gcc or clang) on the PATH"
)

# Each argument of the program is a cycle: the names of the true conditions, separated by
# commas. Each line of the output is a cycle: the functions called, then the state.
HARNESS_START = """\
#include <stdio.h>
#include <string.h>
#include "{prefix}.h"
#include "{prefix}.h"

static const char *inputs = "";

static bool is_true(const char *name)
{{
    const char *found = strstr(inputs, name);

    printf("%s ", name);
    return found != NULL;
}}
"""

HARNESS_MAIN = """
int main(int argc, char *argv[])
{{
    printf("%d\\n", (int){prefix}_get_state());
    for (int i = 1; i < argc; i++) {{
        inputs = argv[i];
        {prefix}_run();
        printf("%d\\n", (int){prefix}_get_state());
    }}
    return 0;
}}
"""


def harness(model):
    """A main program with the user functions, which print their own name."""
    prefix = f"{model.name}_fsm"
    conditions = {t.condition for s in model.states for t in s.transitions if t.condition}
    functions = [f"{s.name}_startup" for s in model.states]
    functions += [f"{s.name}_routine" for s in model.states]
    text = HARNESS_START.format(prefix=prefix)
    if not conditions:
        text = text[: text.index("static const char")] + 'static const char *inputs = "";\n'
    for name in sorted(conditions):
        text += f'\nbool {model.name}_{name}(void)\n{{\n    return is_true("{name}");\n}}\n'
    for name in functions:
        text += f'\nvoid {model.name}_{name}(void)\n{{\n    printf("{name} ");\n}}\n'
    return text + HARNESS_MAIN.format(prefix=prefix)


def compile_c(directory, *arguments):
    result = subprocess.run(
        [COMPILER, *FLAGS, *arguments], cwd=directory, capture_output=True, text=True, check=False
    )
    assert result.returncode == 0, result.stderr


@pytest.fixture
def write_files(tmp_path):
    def write(model):
        prefix = f"{model.name}_fsm"
        files = {
            f"{prefix}.h": generate_header(model),
            f"{prefix}.c": generate_source(model),
            f"{prefix}_user.c": generate_user_source(model),
            "harness.c": harness(model),
        }
        for name, text in files.items():
            (tmp_path / name).write_text(text, encoding="utf-8")
        return tmp_path, prefix

    return write


@pytest.fixture
def run_machine(write_files):
    def run(model, *cycles):
        directory, prefix = write_files(model)
        program = directory / "machine.exe"
        compile_c(directory, f"{prefix}.c", "harness.c", "-o", str(program))
        result = subprocess.run(
            [program, *cycles], capture_output=True, text=True, check=True, timeout=10
        )
        names = ["none", *(state.name for state in model.states)]
        lines = [line.split() for line in result.stdout.splitlines()]
        return [(calls, names[int(state)]) for *calls, state in lines]

    return run


@pytest.mark.parametrize("model", [MOTOR, CHAIN, ALONE], ids=lambda model: model.name)
def test_no_compiler_warnings(write_files, model):
    directory, prefix = write_files(model)
    # Object files are needed: with -fsyntax-only GCC does not report unused functions
    compile_c(directory, "-c", f"{prefix}.c", f"{prefix}_user.c", "harness.c")


needs_execution = pytest.mark.skipif(not RUN, reason="executed in CI or with FSMFORGE_RUN_C=1")


@needs_execution
def test_behavior_of_the_complete_example(run_machine):
    cycles = [
        ("", ["idle_startup", "idle_routine"], "idle"),
        ("", ["is_overcurrent", "is_start_requested", "idle_routine"], "idle"),
        (
            "is_start_requested",
            ["is_overcurrent", "is_start_requested", "running_startup", "running_routine"],
            "running",
        ),
        ("", ["is_overcurrent", "is_stop_requested", "running_routine"], "running"),
        # Both conditions are true: the first one wins and the second is not evaluated
        (
            "is_stop_requested,is_overcurrent",
            ["is_overcurrent", "fault_startup", "fault_routine"],
            "fault",
        ),
        ("is_overcurrent", ["is_reset_requested", "fault_routine"], "fault"),
        ("is_reset_requested", ["is_reset_requested", "idle_startup", "idle_routine"], "idle"),
    ]
    assert run_machine(MOTOR, *(inputs for inputs, _, _ in cycles)) == [
        ([], "none"),
        *((calls, state) for _, calls, state in cycles),
    ]


@needs_execution
def test_one_transition_per_cycle_and_transition_to_the_same_state(run_machine):
    assert run_machine(CHAIN, "", "", "", "", "is_restart_requested") == [
        ([], "none"),
        (["first_startup", "first_routine"], "first"),
        (["second_startup", "second_routine"], "second"),
        (["third_startup", "third_routine"], "third"),
        (["is_restart_requested", "third_routine"], "third"),
        (["is_restart_requested", "third_startup", "third_routine"], "third"),
    ]


@needs_execution
def test_smallest_machine(run_machine):
    assert run_machine(ALONE, "", "") == [
        ([], "none"),
        (["only_startup", "only_routine"], "only"),
        (["only_routine"], "only"),
    ]
