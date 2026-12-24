"""C code generator for finite state machines."""

from importlib.metadata import version

from fsmforge.description import State, StateMachine

__all__ = ["State", "StateMachine"]
__version__ = version("fsmforge")
