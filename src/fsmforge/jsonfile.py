"""JSON front-end: a file holds the description of one state machine.

Reading checks only the structure of the file: the machine can still have errors, so that
an incomplete one can be saved and completed later.
"""

import json

from fsmforge.description import DescriptionError
from fsmforge.model import MachineModel, StateModel, TransitionModel

FORMAT = 1

TYPE_NAMES = {
    str: "a string",
    bool: "true or false",
    int: "an integer",
    list: "a list",
    (str, type(None)): "a string or null",
}

MACHINE_FIELDS = {"format": int, "name": str, "initial": (str, type(None)), "states": list}
STATE_FIELDS = {"name": str, "startup": bool, "routine": bool, "transitions": list}
TRANSITION_FIELDS = {"target": str}
TRANSITION_OPTIONAL_FIELDS = {"when": str}


def parse_machine(text):
    """Return the model of the machine described by a JSON text.

    All the errors in the structure are reported together, one for each line of the
    exception. A text that is not JSON raises json.JSONDecodeError.
    """
    data = json.loads(text, object_pairs_hook=_unique_fields)
    _check_format(data)

    errors = _field_errors(data, "machine", MACHINE_FIELDS)
    states = data.get("states")
    for i, state in enumerate(states if isinstance(states, list) else []):
        place = f"states[{i}]"
        errors += _field_errors(state, place, STATE_FIELDS)
        transitions = state.get("transitions") if isinstance(state, dict) else None
        for j, transition in enumerate(transitions if isinstance(transitions, list) else []):
            errors += _field_errors(
                transition,
                f"{place}.transitions[{j}]",
                TRANSITION_FIELDS,
                TRANSITION_OPTIONAL_FIELDS,
            )
    if errors:
        raise DescriptionError("\n".join(errors))

    initial = data["initial"]
    names = [state["name"] for state in states]
    if initial is not None and initial not in names:
        raise DescriptionError(f"initial state '{initial}': it does not exist")
    return MachineModel(
        name=data["name"],
        states=tuple(
            StateModel(
                name=state["name"],
                # If the name is repeated only the first state counts: the repetition is
                # reported by the checks on the model
                initial=initial is not None and i == names.index(initial),
                startup=state["startup"],
                routine=state["routine"],
                transitions=tuple(
                    TransitionModel(transition["target"], transition.get("when"))
                    for transition in state["transitions"]
                ),
            )
            for i, state in enumerate(states)
        ),
    )


def format_machine(machine):
    """Return the JSON text of a machine, with one line for each transition."""
    initial = [state.name for state in machine.states if state.initial]
    if len(initial) > 1:
        raise ValueError(f"more than one initial state: {', '.join(initial)}")

    states = _list([_format_state(state) for state in machine.states], indent=2)
    return (
        "{\n"
        f'  "format": {FORMAT},\n'
        f'  "name": {json.dumps(machine.name)},\n'
        f'  "initial": {json.dumps(initial[0] if initial else None)},\n'
        f'  "states": {states}\n'
        "}\n"
    )


def _format_state(state):
    transitions = _list([_format_transition(item) for item in state.transitions], indent=6)
    return (
        "{\n"
        f'      "name": {json.dumps(state.name)},\n'
        f'      "startup": {json.dumps(state.startup)},\n'
        f'      "routine": {json.dumps(state.routine)},\n'
        f'      "transitions": {transitions}\n'
        "    }"
    )


def _format_transition(transition):
    text = f'"target": {json.dumps(transition.target)}'
    if transition.condition is not None:
        text += f', "when": {json.dumps(transition.condition)}'
    return f"{{ {text} }}"


def _list(items, indent):
    if not items:
        return "[]"
    margin = " " * indent
    return "[\n" + ",\n".join(f"{margin}  {item}" for item in items) + f"\n{margin}]"


def _unique_fields(pairs):
    """Build an object, but refuse repeated fields: Python would keep only the last one."""
    fields = {}
    for name, value in pairs:
        if name in fields:
            raise DescriptionError(f"field '{name}': written more than once in the same object")
        fields[name] = value
    return fields


def _check_format(data):
    """Refuse other versions first: their fields can be different."""
    if not isinstance(data, dict):
        raise DescriptionError("machine: it must be an object")
    version = data.get("format")
    if _has_type(version, int) and version != FORMAT:
        raise DescriptionError(f"format {version}: not supported, only {FORMAT} is")


def _field_errors(value, place, required, optional=None):
    if not isinstance(value, dict):
        return [f"{place}: it must be an object"]
    known = required | (optional or {})
    errors = [f"{place}: missing field '{name}'" for name in required if name not in value]
    for name, content in value.items():
        if name not in known:
            errors.append(f"{place}: unknown field '{name}'")
        elif not _has_type(content, known[name]):
            errors.append(f"{place}: field '{name}' must be {TYPE_NAMES[known[name]]}")
    return errors


def _has_type(value, expected):
    # In Python True is also an integer
    return isinstance(value, expected) and not (expected is int and isinstance(value, bool))
