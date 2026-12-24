# fsmforge

[![CI](https://github.com/sandrosalvato94/fsmforge/actions/workflows/ci.yml/badge.svg?branch=develop)](https://github.com/sandrosalvato94/fsmforge/actions/workflows/ci.yml)
![Python 3.11+](https://img.shields.io/badge/python-3.11%2B-blue)
![Generated code: C99](https://img.shields.io/badge/generated%20code-C99-blue)
[![License: MIT](https://img.shields.io/badge/license-MIT-green)](LICENSE)

**Draw the state machine, get the C code.** fsmforge writes the repetitive part of a finite
state machine for your firmware: enum, transition table, prototypes and execution. You write
only *when* to change state and *what* to do in it.

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/images/gui-dark.png">
  <img src="docs/images/gui-light.png" alt="The fsmforge page: on the left the map of a motor with the states idle, running and fault; on the right the transitions of the state idle, the result of the checks and the command that generates the C code.">
</picture>

## Why

A large state machine written by hand goes wrong in silent ways: an enum and a table that no
longer match, a row out of order, an entry action that runs twice. With fsmforge:

- **The machine is described once**, in the browser, in Python or in JSON. Enum, table and
  prototypes all come from there, so they always match each other.
- **Mistakes stop the generation.** Missing initial state, transitions that can never be
  taken, names that collide in C: they are reported before any file is written.
- **Your code is never touched.** Your functions are in a separate file, created once. If one
  is missing, the linker tells you.
- **The generated code is plain C99**: constant tables, no dynamic memory, no libraries, no
  null pointers. It is compiled with warnings as errors, and executed, at every change of
  fsmforge.

## Quick start

Requires Python 3.11 or later. fsmforge is not on PyPI yet: install it from GitHub.

```shell
python -m pip install git+https://github.com/sandrosalvato94/fsmforge.git@main
```

**1. Draw the machine** in the browser and save it:

```shell
fsmforge gui motor.json
```

**2. Generate the C code:**

```shell
fsmforge generate motor.json --output src/motor
```

| File | Content |
|------|---------|
| `motor_fsm.h`, `motor_fsm.c` | The state machine. Rewritten when the description changes: do not edit them. |
| `motor_fsm_user.c` | Your functions. Created empty the first time and never modified afterwards. |

**3. Fill in your functions** in `motor_fsm_user.c`:

```c
bool motor_is_overcurrent(void)
{
    return adc_read(CURRENT_SENSOR) > CURRENT_LIMIT;
}

void motor_running_routine(void)
{
    pwm_set(speed);
}
```

**4. Run the machine** in your main loop or in a task:

```c
#include "motor_fsm.h"

while (1) {
    motor_fsm_run();
}
```

`python -m fsmforge` is equivalent to the `fsmforge` command.

## How the machine behaves

- Every state has two functions, which can be left empty: `startup` runs once when the state
  is entered, `routine` at every cycle.
- A condition is a C function that returns `bool`. The transitions of a state are evaluated
  in order: the first true one is taken, at most one per cycle. A transition without a
  condition is always taken.
- In a cycle the conditions come first, then the `routine` of the resulting state. If the
  condition of a fault is already true, the `routine` of the old state does not run again.
- The `startup` of the initial state runs at the first call of `motor_fsm_run()`: configure
  the hardware it uses before that call.
- `motor_fsm_get_state()` returns the current state.

## The generated code

Everything about a state is in one place:

```c
[MOTOR_FSM_STATE_RUNNING] = {
    .state = MOTOR_FSM_STATE_RUNNING,
    .startup = motor_running_startup,
    .routine = motor_running_routine,
    .transitions = {
        { MOTOR_FSM_STATE_FAULT, motor_is_overcurrent },
        { MOTOR_FSM_STATE_IDLE, motor_is_stop_requested },
    },
},
```

And this is all the code that runs it:

```c
void motor_fsm_run(void)
{
    for (int i = 0; i < MOTOR_FSM_MAX_TRANSITIONS; i++) {
        if (current->transitions[i].condition()) {
            current = &states[current->transitions[i].target];
            current->startup();
            break;
        }
    }
    current->routine();
}
```

See the complete [header](tests/data/motor_fsm.h), [source](tests/data/motor_fsm.c) and
[user file](tests/data/motor_fsm_user.c) of this example.

## Describe the machine as text

The page saves a JSON file, but you can also write the description by hand. Python is
convenient for large machines, because loops can add the same transition to many states.

<details>
<summary><b>Python</b>: <code>motor.py</code></summary>

```python
from fsmforge import State, StateMachine


class Motor(StateMachine):
    idle = State(initial=True)
    running = State()
    fault = State()

    idle.to(fault, when="is_overcurrent")
    idle.to(running, when="is_start_requested")
    running.to(fault, when="is_overcurrent")
    running.to(idle, when="is_stop_requested")
    fault.to(idle, when="is_reset_requested")
```

A Python description is executed as code: run only files that you trust. A file can contain
more than one machine.

</details>

<details>
<summary><b>JSON</b>: <code>motor.json</code></summary>

```json
{
  "format": 1,
  "name": "motor",
  "initial": "idle",
  "states": [
    {
      "name": "idle",
      "transitions": [
        { "target": "fault", "when": "is_overcurrent" },
        { "target": "running", "when": "is_start_requested" }
      ]
    },
    {
      "name": "running",
      "transitions": [
        { "target": "fault", "when": "is_overcurrent" },
        { "target": "idle", "when": "is_stop_requested" }
      ]
    },
    {
      "name": "fault",
      "transitions": [
        { "target": "idle", "when": "is_reset_requested" }
      ]
    }
  ]
}
```

Only `when` can be omitted. `initial` is `null` until the initial state is chosen. A JSON
description is only read, never executed.

</details>

## When the machine changes

Generate again. The command says what it did and which functions you have to add:

```text
> fsmforge generate motor.json --output src/motor
motor_fsm.h: updated
motor_fsm.c: updated
motor_fsm_user.c: kept, functions to add:
    bool motor_is_service_requested(void)
    void motor_service_startup(void)
    void motor_service_routine(void)
```

If the description has errors, no file is written:

```text
> fsmforge generate motor.json --output src/motor
error: motor: state 'idle': condition 'is hot': not a valid C name
error: motor: state 'idle': the transition to 'running' is never evaluated, because it follows one that is always taken
```

With `--user-output` the file with your functions goes to another directory.

## The page

- It works only on your computer and as long as `fsmforge gui` is running: stop it with
  Ctrl+C.
- If the file does not exist, it is created when you save.
- A machine with errors can be saved and completed later: the page shows the same errors as
  `fsmforge generate`.

## Status

Early development: everything described here works, but until version 1.0 the format of the
description and the generated code can still change. The [changelog](CHANGELOG.md) lists the
incompatible changes.

If you try it on a real machine, [open an issue](https://github.com/sandrosalvato94/fsmforge/issues)
and tell what was missing.

## Development

Development uses Python 3.13. On Windows, from the root of the repository:

```powershell
py -3.13 -m venv .venv
.venv\Scripts\python -m pip install -r requirements-dev.txt
```

Install the package and run the tests:

```powershell
.venv\Scripts\python scripts\run_tests.py
```

The tests of the graphical interface use Microsoft Edge and are skipped if it is not
installed.

- [Workflow](docs/workflow.md): working rules of the project.
- [Decisions](docs/decisions.md): log of the decisions taken and still open.

## License

[MIT](LICENSE)

The C code generated by fsmforge is not covered by this license: you can use it in any
project, including proprietary ones, without restrictions.
