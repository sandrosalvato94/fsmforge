import pytest

from fsmforge.checks import find_errors, find_warnings
from fsmforge.model import MachineModel, StateModel, TransitionModel


def machine(*states, name="motor"):
    return MachineModel(name=name, states=states)


def idle_with(*transitions):
    """A machine whose initial state has the given transitions."""
    return machine(
        StateModel("idle", initial=True, transitions=transitions),
        StateModel("running"),
    )


def test_valid_machine():
    model = idle_with(
        TransitionModel("running", "is_start_requested"),
        TransitionModel("running", "is_test_requested"),
        TransitionModel("idle"),
    )
    assert find_errors(model) == []
    assert find_warnings(model) == []


def test_condition_shared_by_two_states():
    model = machine(
        StateModel("idle", initial=True, transitions=(TransitionModel("fault", "is_hot"),)),
        StateModel("fault", transitions=(TransitionModel("idle", "is_hot"),)),
    )
    assert find_errors(model) == []


@pytest.mark.parametrize(
    ("model", "expected"),
    [
        (machine(), "no initial state"),
        (machine(StateModel("idle")), "no initial state"),
        (
            machine(StateModel("idle", initial=True), StateModel("running", initial=True)),
            "more than one initial state: idle, running",
        ),
        (
            machine(StateModel("idle", initial=True), name="velocità"),
            "machine 'velocità': not a valid C name",
        ),
        (machine(StateModel("però", initial=True)), "state 'però': not a valid C name"),
        (
            machine(StateModel("None", initial=True)),
            "state 'None': name reserved for the generator",
        ),
        (
            machine(StateModel("idle", initial=True), StateModel("Idle")),
            "state 'Idle': same C name as state 'idle'",
        ),
        (
            idle_with(TransitionModel("missing", "is_hot")),
            "state 'idle': a transition leads to 'missing', which does not exist",
        ),
        (
            idle_with(TransitionModel("running", "is hot")),
            "state 'idle': condition 'is hot': not a valid C name",
        ),
        (
            idle_with(TransitionModel("running", "")),
            "state 'idle': condition '': not a valid C name",
        ),
        (
            idle_with(TransitionModel("running", "is_hot"), TransitionModel("idle", "is_hot")),
            "state 'idle': condition 'is_hot': used more than once, only the first one counts",
        ),
        (
            idle_with(TransitionModel("running"), TransitionModel("idle", "is_hot")),
            (
                "state 'idle': the transition to 'idle' is never evaluated, "
                "because it follows one that is always taken"
            ),
        ),
        (
            idle_with(TransitionModel("running", "always_true")),
            (
                "state 'idle': condition 'always_true': name reserved for the generator; "
                "for a transition that is always taken, omit the condition"
            ),
        ),
        (
            idle_with(TransitionModel("running", "fsm_run")),
            "state 'idle': condition 'fsm_run': same C name as a function of the generator",
        ),
        (
            idle_with(TransitionModel("running", "fsm_state_t")),
            "state 'idle': condition 'fsm_state_t': same C name as the type of the states",
        ),
        (
            idle_with(TransitionModel("running", "running_routine")),
            "state 'idle': condition 'running_routine': same C name as the function of a state",
        ),
    ],
)
def test_single_error(model, expected):
    assert find_errors(model) == [expected]


def test_all_the_errors_are_reported():
    model = machine(
        StateModel("none", transitions=(TransitionModel("missing", "is hot"),)),
    )
    assert len(find_errors(model)) == 4


def test_unreachable_states():
    model = machine(
        StateModel("idle", initial=True, transitions=(TransitionModel("idle", "is_hot"),)),
        StateModel("running", transitions=(TransitionModel("fault", "is_hot"),)),
        StateModel("fault", transitions=(TransitionModel("running", "is_reset"),)),
    )
    assert find_errors(model) == []
    assert find_warnings(model) == [
        "state 'running': not reachable from the initial state",
        "state 'fault': not reachable from the initial state",
    ]
