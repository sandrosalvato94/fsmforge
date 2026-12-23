"""Neutral model of a state machine.

Front-ends fill it, the checks and the C generator read it: neither depends on how the
machine was described.
"""

from dataclasses import dataclass


@dataclass(frozen=True)
class TransitionModel:
    """A possible exit from a state. Without a condition it is always taken."""

    target: str
    condition: str | None = None


@dataclass(frozen=True)
class StateModel:
    """A state. The order of its transitions is their priority."""

    name: str
    initial: bool = False
    startup: bool = False
    routine: bool = False
    transitions: tuple[TransitionModel, ...] = ()


@dataclass(frozen=True)
class MachineModel:
    """A state machine. Its name is the prefix of all the generated C names."""

    name: str
    states: tuple[StateModel, ...]
