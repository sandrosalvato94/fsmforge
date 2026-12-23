"""Python front-end: a state machine is described as a class.

class Motor(StateMachine):
    idle = State(initial=True)
    running = State(startup=True, routine=True)

    idle.to(running, when="is_start_requested")
    running.to(idle, when="is_stop_requested")
"""

import re

from fsmforge.model import MachineModel, StateModel, TransitionModel


class DescriptionError(Exception):
    """The description cannot be turned into a model."""


class State:
    """A state of the machine. Its name is the attribute it is assigned to."""

    def __init__(self, *, initial=False, startup=False, routine=False):
        self.initial = initial
        self.startup = startup
        self.routine = routine
        self.name = None
        self.owner = None
        self.transitions = []

    def __set_name__(self, owner, name):
        # Only the first name counts: the variable of a "for" loop in the class body
        # is one more name of a state that already has its own
        if self.name is None:
            self.owner = owner
            self.name = name

    def to(self, target, *, when=None):
        """Add a transition; the ones added first have priority.

        "when" is the name of the condition. Without it the transition is always taken.
        """
        if not isinstance(target, State):
            raise TypeError(f"the target of a transition must be a State, not {target!r}")
        if when is not None and not isinstance(when, str):
            raise TypeError(f"the condition must be the name of a C function, not {when!r}")
        self.transitions.append((target, when))


class _Namespace(dict):
    """Names assigned in the class body: a state cannot be overwritten.

    Python would silently drop the first of two states with the same name.
    """

    def __init__(self):
        super().__init__()
        self._first_names = {}

    def __setitem__(self, name, value):
        old = self.get(name)
        # The variable of a "for" loop can change: it is not the first name of its state
        if isinstance(old, State) and old is not value and self._first_names[old] == name:
            raise DescriptionError(f"state '{name}': defined more than once")
        if isinstance(value, State):
            self._first_names.setdefault(value, name)
        super().__setitem__(name, value)


class _StateMachineType(type):
    @classmethod
    def __prepare__(mcs, name, bases, **kwargs):
        return _Namespace()


class StateMachine(metaclass=_StateMachineType):
    """Base class of the descriptions."""


def build_model(machine):
    """Return the model of a machine described as a subclass of StateMachine."""
    states = []
    for value in vars(machine).values():
        if isinstance(value, State) and value.owner is machine and value not in states:
            states.append(value)

    errors = [
        f"state '{state.name}': a transition leads to {_describe_foreign(target)}"
        for state in states
        for target, _ in state.transitions
        if target.owner is not machine
    ]
    if errors:
        raise DescriptionError("\n".join(errors))

    return MachineModel(
        name=_snake_case(machine.__name__),
        states=tuple(
            StateModel(
                name=state.name,
                initial=state.initial,
                startup=state.startup,
                routine=state.routine,
                transitions=tuple(
                    TransitionModel(target=target.name, condition=when)
                    for target, when in state.transitions
                ),
            )
            for state in states
        ),
    )


def _describe_foreign(target):
    if target.owner is None:
        return "a state that is not an attribute of the machine"
    return f"'{target.name}', a state of the machine '{target.owner.__name__}'"


def _snake_case(name):
    """MotorControl -> motor_control, HTTPServer -> http_server."""
    name = re.sub(r"([A-Z]+)([A-Z][a-z])", r"\1_\2", name)
    return re.sub(r"([a-z0-9])([A-Z])", r"\1_\2", name).lower()
