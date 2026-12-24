"""State machines used by the tests of the C generator."""

from fsmforge import State, StateMachine
from fsmforge.description import build_model


class Motor(StateMachine):
    """The complete example: the files expected for it are in tests/data."""

    idle = State(initial=True, startup=True)
    running = State(startup=True, routine=True)
    fault = State(startup=True)

    idle.to(fault, when="is_overcurrent")
    idle.to(running, when="is_start_requested")
    running.to(fault, when="is_overcurrent")
    running.to(idle, when="is_stop_requested")
    fault.to(idle, when="is_reset_requested")


class Chain(StateMachine):
    """Transitions always taken, a transition to the same state, no unused entries."""

    first = State(initial=True, startup=True, routine=True)
    second = State(routine=True)
    third = State(startup=True, routine=True)

    first.to(second)
    second.to(third)
    third.to(third, when="is_restart_requested")


class Alone(StateMachine):
    """The smallest machine: no transitions and no user functions."""

    only = State(initial=True)


MOTOR = build_model(Motor)
CHAIN = build_model(Chain)
ALONE = build_model(Alone)
