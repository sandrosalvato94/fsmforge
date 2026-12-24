import json

import pytest
from machines import ALONE, CHAIN, MOTOR

from fsmforge.checks import find_errors
from fsmforge.description import DescriptionError
from fsmforge.jsonfile import format_machine, parse_machine
from fsmforge.model import MachineModel, StateModel, TransitionModel


def description(**changes):
    """A correct description with a state and a transition, except for the changes."""
    transition = {"target": "idle", "when": "is_reset_requested"}
    state = {"name": "idle", "startup": False, "routine": True, "transitions": [transition]}
    return {"format": 1, "name": "motor", "initial": "idle", "states": [state], **changes}


def state(**changes):
    return description(states=[description()["states"][0] | changes])


def errors(data):
    with pytest.raises(DescriptionError) as error_info:
        parse_machine(json.dumps(data))
    return str(error_info.value).splitlines()


@pytest.mark.parametrize("machine", [MOTOR, CHAIN, ALONE], ids=lambda machine: machine.name)
def test_written_machine_is_read_back(machine):
    assert parse_machine(format_machine(machine)) == machine


@pytest.mark.parametrize(
    "machine",
    [
        MachineModel("", ()),
        MachineModel("motor", (StateModel("idle"),)),
        MachineModel(
            'mo"tor\\', (StateModel("velocità\n", transitions=(TransitionModel("lost", ""),)),)
        ),
    ],
    ids=["empty", "no initial state", "wrong names"],
)
def test_machine_with_errors_can_be_saved(machine):
    assert find_errors(machine)
    assert parse_machine(format_machine(machine)) == machine


def test_two_initial_states_cannot_be_written():
    machine = MachineModel("motor", (StateModel("a", initial=True), StateModel("b", initial=True)))
    with pytest.raises(ValueError, match="more than one initial state: a, b"):
        format_machine(machine)


def test_transition_without_condition():
    model = parse_machine(json.dumps(state(transitions=[{"target": "idle"}])))
    assert model.states[0].transitions == (TransitionModel("idle"),)


def test_repeated_state_is_reported_by_the_checks():
    data = description(states=description()["states"] * 2)
    assert find_errors(parse_machine(json.dumps(data))) == [
        "state 'idle': same C name as state 'idle'"
    ]


@pytest.mark.parametrize(
    ("data", "expected"),
    [
        ([], "machine: it must be an object"),
        (description(format=2), "format 2: not supported, only 1 is"),
        (description(format=True), "machine: field 'format' must be an integer"),
        (description(name=None), "machine: field 'name' must be a string"),
        (description(initial=0), "machine: field 'initial' must be a string or null"),
        (description(initial="lost"), "initial state 'lost': it does not exist"),
        (description(states={}), "machine: field 'states' must be a list"),
        (description(states=["idle"]), "states[0]: it must be an object"),
        (description(author="me"), "machine: unknown field 'author'"),
        (state(startup=1), "states[0]: field 'startup' must be true or false"),
        (state(transitions=None), "states[0]: field 'transitions' must be a list"),
        (state(transitions=["idle"]), "states[0].transitions[0]: it must be an object"),
        (state(transitions=[{}]), "states[0].transitions[0]: missing field 'target'"),
        (
            state(transitions=[{"target": "idle", "when": None}]),
            "states[0].transitions[0]: field 'when' must be a string",
        ),
    ],
)
def test_error_in_the_structure(data, expected):
    assert errors(data) == [expected]


@pytest.mark.parametrize("name", ["format", "name", "initial", "states"])
def test_missing_field_of_the_machine(name):
    data = description()
    del data[name]
    assert errors(data) == [f"machine: missing field '{name}'"]


@pytest.mark.parametrize("name", ["name", "startup", "routine", "transitions"])
def test_missing_field_of_a_state(name):
    data = description()
    del data["states"][0][name]
    assert errors(data) == [f"states[0]: missing field '{name}'"]


def test_all_the_errors_are_reported_together():
    data = description(name=1, states=[{"name": "idle", "transitions": [{"when": 2}]}])
    assert errors(data) == [
        "machine: field 'name' must be a string",
        "states[0]: missing field 'startup'",
        "states[0]: missing field 'routine'",
        "states[0].transitions[0]: missing field 'target'",
        "states[0].transitions[0]: field 'when' must be a string",
    ]


def test_repeated_field():
    with pytest.raises(DescriptionError, match="field 'name': written more than once"):
        parse_machine('{"format": 1, "name": "motor", "name": "pump"}')
