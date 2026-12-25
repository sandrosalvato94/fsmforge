"""Checks on the model, before any C code is generated."""

import re

C_NAME = re.compile(r"[A-Za-z_][A-Za-z0-9_]*")

# Dummy state added by the generator: the machine starts from it
RESERVED_STATE = "none"

# Conditions written by the generator
RESERVED_CONDITIONS = ("always_true", "always_false")

# With the prefix of the machine, they would be the public functions <machine>_fsm_run()
# and <machine>_fsm_get_state()
PUBLIC_FUNCTIONS = ("fsm_run", "fsm_get_state")

# With the prefix of the machine, it would be the type <machine>_fsm_state_t
STATE_TYPE = "fsm_state_t"


def find_errors(machine):
    """Return the problems that prevent the generation, as a list of messages."""
    errors = []
    if not C_NAME.fullmatch(machine.name):
        errors.append(f"machine '{machine.name}': not a valid C name")

    initial = [state.name for state in machine.states if state.initial]
    if not initial:
        errors.append("no initial state")
    elif len(initial) > 1:
        errors.append(f"more than one initial state: {', '.join(initial)}")

    errors += _state_name_errors(machine)
    names = {state.name for state in machine.states}
    functions = _state_functions(machine)
    for state in machine.states:
        errors += [
            f"state '{state.name}': {problem}"
            for problem in _transition_errors(state, names, functions)
        ]
    return errors


def find_warnings(machine):
    """Return the suspicious points of a machine without errors, as a list of messages."""
    targets = {
        state.name: [transition.target for transition in state.transitions]
        for state in machine.states
    }
    to_visit = [state.name for state in machine.states if state.initial]
    reached = set()
    while to_visit:
        name = to_visit.pop()
        if name not in reached:
            reached.add(name)
            to_visit += targets[name]
    return [
        f"state '{state.name}': not reachable from the initial state"
        for state in machine.states
        if state.name not in reached
    ]


def _state_name_errors(machine):
    errors = []
    seen = {}
    for state in machine.states:
        # Enum constants are uppercase: names that differ only by case would collide
        key = state.name.lower()
        if not C_NAME.fullmatch(state.name):
            errors.append(f"state '{state.name}': not a valid C name")
        elif key == RESERVED_STATE:
            errors.append(f"state '{state.name}': name reserved for the generator")
        elif key in seen:
            errors.append(f"state '{state.name}': same C name as state '{seen[key]}'")
        seen.setdefault(key, state.name)
    return errors


def _state_functions(machine):
    return {f"{state.name}_{kind}" for state in machine.states for kind in ("startup", "routine")}


def _transition_errors(state, names, functions):
    seen = set()
    always_taken = False
    for transition in state.transitions:
        condition = transition.condition
        if transition.target not in names:
            yield f"a transition leads to '{transition.target}', which does not exist"
        if always_taken:
            yield (
                f"the transition to '{transition.target}' is never evaluated, "
                "because it follows one that is always taken"
            )

        if condition is None:
            always_taken = True
        elif condition in RESERVED_CONDITIONS:
            yield (
                f"condition '{condition}': name reserved for the generator; "
                "for a transition that is always taken, omit the condition"
            )
        elif condition in PUBLIC_FUNCTIONS:
            yield f"condition '{condition}': same C name as a function of the generator"
        elif condition == STATE_TYPE:
            yield f"condition '{condition}': same C name as the type of the states"
        elif not C_NAME.fullmatch(condition):
            yield f"condition '{condition}': not a valid C name"
        elif condition in functions:
            yield f"condition '{condition}': same C name as the function of a state"
        elif condition in seen:
            yield f"condition '{condition}': used more than once, only the first one counts"
        seen.add(condition)
