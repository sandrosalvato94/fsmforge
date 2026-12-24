from pathlib import Path

import pytest
from machines import ALONE, CHAIN, MOTOR

from fsmforge.cgen import generate_header, generate_source, generate_user_source

DATA = Path(__file__).parent / "data"


@pytest.mark.parametrize(
    ("generate", "file_name"),
    [
        (generate_header, "motor_fsm.h"),
        (generate_source, "motor_fsm.c"),
        (generate_user_source, "motor_fsm_user.c"),
    ],
)
def test_complete_example(generate, file_name):
    assert generate(MOTOR) == (DATA / file_name).read_text(encoding="utf-8")


def test_always_false_only_with_unused_entries():
    assert "always_false" in generate_source(MOTOR)
    assert "always_false" not in generate_source(CHAIN)


def test_condition_shared_by_two_states_is_declared_once():
    assert generate_header(MOTOR).count("motor_is_overcurrent") == 1
    assert generate_user_source(MOTOR).count("motor_is_overcurrent") == 1


def test_every_state_has_its_functions_except_the_dummy_one():
    source = generate_source(CHAIN)
    for name in ("first", "second", "third"):
        assert f".startup = chain_{name}_startup," in source
        assert f".routine = chain_{name}_routine," in source
    assert source.count("= do_nothing,") == 2


def test_machine_without_conditions():
    assert "bool alone_" not in generate_header(ALONE)
    assert "Conditions" not in generate_user_source(ALONE)
    assert "void alone_only_routine(void)" in generate_user_source(ALONE)
