import pytest

from fsmforge import State, StateMachine
from fsmforge.description import DescriptionError, build_model
from fsmforge.model import MachineModel, StateModel, TransitionModel


def test_model_of_a_complete_machine():
    class Motor(StateMachine):
        idle = State(initial=True)
        running = State(startup=True, routine=True)

        idle.to(running, when="is_start_requested")
        running.to(idle, when="is_stop_requested")

    assert build_model(Motor) == MachineModel(
        name="motor",
        states=(
            StateModel(
                name="idle",
                initial=True,
                transitions=(TransitionModel("running", "is_start_requested"),),
            ),
            StateModel(
                name="running",
                startup=True,
                routine=True,
                transitions=(TransitionModel("idle", "is_stop_requested"),),
            ),
        ),
    )


def test_transitions_keep_the_order_of_the_description():
    class Motor(StateMachine):
        idle = State(initial=True)
        running = State()
        fault = State()

        idle.to(fault, when="is_overcurrent")
        idle.to(running, when="is_start_requested")
        idle.to(idle)

    assert build_model(Motor).states[0].transitions == (
        TransitionModel("fault", "is_overcurrent"),
        TransitionModel("running", "is_start_requested"),
        TransitionModel("idle", None),
    )


def test_loop_variable_is_not_a_new_state():
    class Motor(StateMachine):
        idle = State(initial=True)
        running = State()
        fault = State()

        for state in (idle, running):
            state.to(fault, when="is_overcurrent")

    model = build_model(Motor)
    assert [state.name for state in model.states] == ["idle", "running", "fault"]
    assert [len(state.transitions) for state in model.states] == [1, 1, 0]


def test_state_defined_twice():
    with pytest.raises(DescriptionError, match="state 'idle': defined more than once"):

        class Motor(StateMachine):
            idle = State(initial=True)
            idle = State()  # noqa: PIE794 - the duplicate is what is tested


def test_states_created_in_a_loop_with_the_same_name():
    with pytest.raises(DescriptionError, match="state 'channel': defined more than once"):

        class Motor(StateMachine):
            for _ in range(2):
                channel = State()


@pytest.mark.parametrize(
    ("class_name", "expected"),
    [
        ("Motor", "motor"),
        ("MotorControl", "motor_control"),
        ("HTTPServer", "http_server"),
        ("Motor2Control", "motor2_control"),
        ("motor_control", "motor_control"),
    ],
)
def test_machine_name(class_name, expected):
    assert build_model(type(class_name, (StateMachine,), {})).name == expected


def test_transition_to_a_state_of_another_machine():
    class Pump(StateMachine):
        idle = State(initial=True)

    class Motor(StateMachine):
        idle = State(initial=True)

        idle.to(Pump.idle, when="is_start_requested")

    with pytest.raises(DescriptionError, match="'idle', a state of the machine 'Pump'"):
        build_model(Motor)


def test_transition_to_a_state_outside_the_machine():
    class Motor(StateMachine):
        idle = State(initial=True)

        idle.to(State(), when="is_start_requested")

    with pytest.raises(DescriptionError, match="not an attribute of the machine"):
        build_model(Motor)


def test_target_must_be_a_state():
    with pytest.raises(TypeError, match="must be a State, not 'running'"):
        State().to("running")


def test_condition_must_be_a_name():
    with pytest.raises(TypeError, match="must be the name of a C function"):
        State().to(State(), when=True)
