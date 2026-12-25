"""Tests of the page of the graphical interface, in Microsoft Edge.

The installed browser is used, without downloading another one.
"""

import os
import re
import threading
from pathlib import Path

import pytest
from machines import MOTOR
from playwright.sync_api import Error, expect, sync_playwright

from fsmforge.gui import Document, create_server
from fsmforge.jsonfile import format_machine, parse_machine
from fsmforge.model import MachineModel, StateModel, TransitionModel


def states(**transitions):
    return tuple(
        StateModel(name, i == 0, tuple(TransitionModel(*transition) for transition in items))
        for i, (name, items) in enumerate(transitions.items())
    )


CHARGER = MachineModel(
    "charger",
    states(
        boot=[("self_test",)],
        self_test=[("fault", "is_test_failed"), ("standby", "is_test_passed")],
        standby=[
            ("fault", "is_overheated"),
            ("precharge", "is_battery_present"),
            ("sleep", "is_idle_timeout"),
        ],
        # Two transitions to the same state, with different priorities
        precharge=[
            ("fault", "is_overheated"),
            ("constant_current", "is_voltage_ok"),
            ("fault", "is_precharge_timeout"),
        ],
        constant_current=[
            ("fault", "is_overheated"),
            ("standby", "is_battery_removed"),
            ("constant_voltage", "is_limit_reached"),
        ],
        constant_voltage=[
            ("fault", "is_overheated"),
            ("standby", "is_battery_removed"),
            ("full", "is_current_low"),
        ],
        full=[("standby", "is_battery_removed"), ("precharge", "is_recharge_needed")],
        sleep=[("standby", "is_wakeup_requested")],
        fault=[("cooling", "is_overheated"), ("boot", "is_reset_requested")],
        cooling=[("fault", "is_cooling_timeout"), ("standby", "is_temperature_ok")],
    ),
)

# Pairs of stops and labels that cover each other
OVERLAPS = """() => {
  const boxes = [...document.querySelectorAll(".stop, .label")].map((group) => {
    const { left, right, top, bottom } = group.querySelector("rect").getBoundingClientRect();
    return { left, right, top, bottom, name: group.textContent };
  });
  return boxes.flatMap((a, i) => boxes.slice(i + 1)
    .filter((b) => a.left < b.right - 1 && b.left < a.right - 1
      && a.top < b.bottom - 1 && b.top < a.bottom - 1)
    .map((b) => `${a.name} / ${b.name}`));
}"""


@pytest.fixture(scope="module")
def browser():
    with sync_playwright() as playwright:
        try:
            browser = playwright.chromium.launch(channel="msedge")
        except Error as error:
            # In CI a missing browser must be an error, not a silent skip
            if os.environ.get("CI") == "true" or "is not found" not in str(error):
                raise
            pytest.skip("Microsoft Edge is not installed")
        yield browser
        browser.close()


@pytest.fixture
def open_page(browser, tmp_path, monkeypatch):
    """Open the page on a machine, saved in motor.json unless it is a new one."""
    monkeypatch.chdir(tmp_path)
    servers = []
    contexts = []
    problems = []

    def open_(machine=MOTOR, new=False, **options):
        if new:
            document = Document(machine)
        else:
            content = format_machine(machine).encode()
            Path("motor.json").write_bytes(content)
            document = Document(machine, Path("motor.json"), content)
        server = create_server(document)
        # Short interval: the server is stopped at the end of every test
        threading.Thread(target=server.serve_forever, args=(0.02,), daemon=True).start()
        servers.append(server)
        context = browser.new_context(**options)
        context.set_default_timeout(5000)
        contexts.append(context)
        page = context.new_page()
        page.on("pageerror", lambda error: problems.append(str(error)))
        page.goto(f"http://127.0.0.1:{server.port}/")
        expect(page.locator("#checks p").first).to_be_visible()
        return page

    yield open_
    for context in contexts:
        context.close()
    for server in servers:
        server.shutdown()
    assert problems == []


def save(page):
    """Save and return the machine in the file."""
    page.click("#save")
    expect(page.locator("#file")).not_to_contain_text("(not saved)")
    return parse_machine(Path("motor.json").read_text(encoding="utf-8"))


def select(page, name):
    page.click(f'[data-state="{name}"]')
    expect(page.locator("#state-name")).to_have_value(name)


def names(machine):
    return [state.name for state in machine.states]


def test_saving_without_changes_keeps_the_file(open_page):
    page = open_page()
    expect(page.locator("#checks")).to_have_text("Ready to generate")
    expect(page.locator("#file")).to_have_text("motor.json")
    expect(page.locator("#command")).to_have_text("fsmforge generate motor.json --output src/motor")
    assert save(page) == MOTOR


def test_new_machine(open_page):
    page = open_page(MachineModel("machine", ()), new=True)
    expect(page.locator("#checks")).to_have_text("error: no initial state")
    expect(page.locator("#command-box")).to_be_hidden()

    # The name of the state is already selected: it can be written immediately
    for number, name in ((1, "idle"), (2, "running")):
        page.click("#add-state")
        expect(page.locator("#state-name")).to_have_value(f"state_{number}")
        expect(page.locator("#state-name")).to_be_focused()
        page.keyboard.type(name)
    page.keyboard.press("Tab")
    select(page, "idle")
    page.click("#add-transition")
    expect(page.locator(".condition")).to_be_focused()
    page.keyboard.type("is_start_requested")
    page.click("#save")
    expect(page.locator("#file-name")).to_have_value("machine.json")
    page.fill("#file-name", "motor.json")
    page.click("#name-ok")
    expect(page.locator("#file")).to_have_text("motor.json")
    expect(page.locator("#command-box")).to_be_visible()
    assert parse_machine(Path("motor.json").read_text(encoding="utf-8")) == MachineModel(
        "machine", states(idle=[("running", "is_start_requested")], running=[])
    )


def test_wrong_name_of_the_file(open_page):
    page = open_page(new=True)
    page.click("#save")
    page.fill("#file-name", "motor.txt")
    page.click("#name-ok")
    expect(page.locator("#notice")).to_contain_text("Not saved. 'motor.txt'")
    page.click("#save")
    page.locator("#name-dialog").get_by_text("Cancel").click()
    expect(page.locator("#file")).to_have_text("new machine")
    assert list(Path().iterdir()) == []


def test_enter_in_the_name_of_the_file_saves(open_page):
    page = open_page(new=True)
    page.click("#save")
    page.fill("#file-name", "motor.json")
    page.press("#file-name", "Enter")
    expect(page.locator("#file")).to_have_text("motor.json")
    assert parse_machine(Path("motor.json").read_text(encoding="utf-8")) == MOTOR

    # An empty name is still refused: the dialog stays open
    page = open_page(new=True)
    page.click("#save")
    page.fill("#file-name", "")
    page.press("#file-name", "Enter")
    expect(page.locator("#name-dialog")).to_be_visible()


def test_rename_a_state(open_page):
    page = open_page()
    page.fill("#state-name", "waiting")
    page.press("#state-name", "Enter")
    expect(page.locator("#notice")).to_contain_text("motor_idle_startup → motor_waiting_startup")
    expect(page.locator("#notice")).to_contain_text("motor_idle_routine → motor_waiting_routine")
    saved = save(page)
    assert format_machine(saved) == format_machine(MOTOR).replace('"idle"', '"waiting"')


@pytest.mark.parametrize(
    ("name", "message"),
    [("running", "There is already a state named running."), (" ", "A state must have a name.")],
)
def test_refused_name_of_a_state(open_page, name, message):
    page = open_page()
    page.fill("#state-name", name)
    page.press("#state-name", "Enter")
    expect(page.locator("#notice")).to_contain_text(message)
    expect(page.locator("#state-name")).to_have_value("idle")
    page.get_by_text("Dismiss").click()
    expect(page.locator("#notice")).to_be_hidden()
    assert save(page) == MOTOR


def test_click_right_after_writing_a_name_is_not_lost(open_page):
    page = open_page()
    page.fill("#state-name", "waiting")
    page.click("#add-transition")
    expect(page.locator(".transition")).to_have_count(3)
    page.fill("#state-name", "idle")
    page.click('[data-state="fault"]')
    expect(page.locator("#state-name")).to_have_value("fault")
    assert names(save(page)) == ["idle", "running", "fault"]


def test_page_is_up_to_date_as_soon_as_the_click_ends(open_page):
    page = open_page()
    # In the page itself: from here some time would pass between the click and the count
    rows = page.evaluate("""() => {
      const button = document.querySelector("#add-transition");
      for (const type of ["pointerdown", "pointerup"]) {
        button.dispatchEvent(new PointerEvent(type, { bubbles: true }));
      }
      button.click();
      return document.querySelectorAll(".transition").length;
    }""")
    assert rows == 3


def test_remove_a_state(open_page):
    page = open_page()
    select(page, "fault")
    page.click("#remove-state")
    expect(page.locator("#remove-list li")).to_have_text(
        ["from idle: is_overcurrent", "from running: is_overcurrent", "to idle: is_reset_requested"]
    )
    page.locator("#remove-dialog").get_by_text("Cancel").click()
    assert save(page) == MOTOR

    page.click("#remove-state")
    page.locator("#remove-dialog button[value=ok]").click()
    assert save(page) == MachineModel(
        "motor",
        states(idle=[("running", "is_start_requested")], running=[("idle", "is_stop_requested")]),
    )


def test_remove_all_the_states(open_page):
    page = open_page(MachineModel("motor", states(idle=[])))
    # Without transitions there is nothing to confirm
    page.click("#remove-state")
    expect(page.locator("#editor")).to_contain_text("This machine has no states")
    expect(page.locator("#checks")).to_have_text("error: no initial state")
    assert save(page) == MachineModel("motor", ())


def test_transitions(open_page):
    page = open_page()
    page.click("#add-transition")
    page.locator(".target").last.select_option("fault")
    page.locator(".condition").last.fill("is_timeout")
    page.get_by_label("Raise priority: transition 3").click()
    page.get_by_label("Lower priority: transition 1").click()
    # Two transitions to the same state, with another one between them
    expected = [
        ("fault", "is_timeout"),
        ("fault", "is_overcurrent"),
        ("running", "is_start_requested"),
    ]
    assert save(page).states[0].transitions == tuple(TransitionModel(*t) for t in expected)

    page.get_by_label("Remove: transition 2").click()
    page.locator(".condition").last.fill("")
    assert save(page).states[0].transitions == (
        TransitionModel("fault", "is_timeout"),
        TransitionModel("running"),
    )


def test_initial_state(open_page):
    page = open_page()
    page.uncheck("#initial")
    expect(page.locator("#checks")).to_have_text("error: no initial state")
    select(page, "running")
    page.check("#initial")
    expect(page.locator("#checks")).to_have_text("Ready to generate")
    assert [state.initial for state in save(page).states] == [False, True, False]


def test_errors_do_not_prevent_saving(open_page):
    page = open_page()
    page.locator(".condition").first.fill("not valid")
    expect(page.locator("#checks")).to_have_text(
        "error: state 'idle': condition 'not valid': not a valid C name"
    )
    expect(page.locator("#file")).to_have_text("motor.json (not saved)")
    assert save(page).states[0].transitions[0].condition == "not valid"


def test_names_are_shown_as_text(open_page):
    page = open_page()
    name = '<img src=x onerror="throw 1">'
    page.fill("#state-name", name)
    page.press("#state-name", "Enter")
    expect(page.locator("#checks")).to_contain_text(f"state '{name}': not a valid C name")
    assert page.locator("img").count() == 0
    page.click("#remove-state")
    expect(page.locator("#remove-title")).to_have_text(f"Remove {name}?")


def test_rename_the_machine(open_page):
    page = open_page()
    page.fill("#machine-name", "pump")
    page.press("#machine-name", "Enter")
    expect(page.locator("#notice")).to_contain_text("motor_fsm_user.c → pump_fsm_user.c")
    expect(page.locator("#command")).to_contain_text("--output src/pump")
    assert save(page) == MachineModel("pump", MOTOR.states)


def test_transition_to_a_missing_state_can_be_corrected(open_page):
    page = open_page(MachineModel("motor", states(idle=[("lost", "is_hot")])))
    expect(page.locator("#checks")).to_contain_text("a transition leads to 'lost'")
    expect(page.locator(".target option:checked")).to_have_text("lost (missing)")
    page.locator(".target").select_option("idle")
    expect(page.locator("#checks")).to_have_text("Ready to generate")


def test_file_changed_by_another_program(open_page):
    page = open_page()
    Path("motor.json").write_text("changed", encoding="utf-8")
    page.uncheck("#initial")
    page.click("#save")
    expect(page.locator("#overwrite-title")).to_have_text("Overwrite motor.json?")
    page.locator("#overwrite-dialog").get_by_text("Cancel").click()
    expect(page.locator("#file")).to_contain_text("(not saved)")
    assert Path("motor.json").read_text(encoding="utf-8") == "changed"

    page.click("#save")
    page.locator("#overwrite-dialog button[value=ok]").click()
    expect(page.locator("#file")).to_have_text("motor.json")
    saved = parse_machine(Path("motor.json").read_text(encoding="utf-8"))
    assert names(saved) == names(MOTOR)
    assert not any(state.initial for state in saved.states)


def test_server_that_does_not_answer(open_page):
    page = open_page()
    page.route(re.compile("/(check|save)$"), lambda route: route.abort())
    page.uncheck("#initial")
    expect(page.locator("#checks")).to_contain_text("fsmforge does not answer")
    page.click("#save")
    expect(page.locator("#notice")).to_contain_text("Not saved. fsmforge does not answer")
    expect(page.locator("#file")).to_contain_text("(not saved)")


def test_keyboard(open_page):
    page = open_page()
    page.focus('[data-state="running"]')
    page.keyboard.press("Enter")
    expect(page.locator("#state-name")).to_have_value("running")
    # The focus is still on the same state of the new drawing
    expect(page.locator('[data-state="running"]')).to_be_focused()

    page.fill("#state-name", "active")
    page.keyboard.press("Control+s")
    expect(page.locator("#file")).to_have_text("motor.json")
    assert names(parse_machine(Path("motor.json").read_text(encoding="utf-8"))) == [
        "idle",
        "active",
        "fault",
    ]


def test_leaving_with_changes_asks_for_confirmation(open_page):
    page = open_page()
    dialogs = []
    page.on("dialog", lambda dialog: (dialogs.append(dialog.type), dialog.accept()))
    page.reload()
    assert dialogs == []
    page.uncheck("#initial")
    page.reload()
    assert dialogs == ["beforeunload"]


LOOPS = MachineModel(
    "loops",
    states(
        idle=[("idle", "is_first"), ("idle", "is_second"), ("run", "is_third"), ("run", "is_4th")],
        run=[("run", "is_retry_requested"), ("idle", "is_stop_requested")],
    ),
)


@pytest.mark.parametrize("scheme", ["light", "dark"])
@pytest.mark.parametrize("machine", [MOTOR, CHARGER, LOOPS], ids=lambda machine: machine.name)
def test_map_is_readable(open_page, machine, scheme):
    page = open_page(machine, color_scheme=scheme, viewport={"width": 1360, "height": 860})
    for state in machine.states:
        select(page, state.name)
        assert page.evaluate(OVERLAPS) == []
        # One line for each transition, also between the same states
        lines = page.locator(".way:not(.dim, .far) .line")
        assert lines.count() == len(state.transitions)
        paths = {line.get_attribute("d") for line in lines.all()}
        assert len(paths) == len(state.transitions)
        labels = [
            label.split()[-1] for label in page.locator(".label.selected").all_text_contents()
        ]
        assert sorted(labels) == sorted(t.condition or "always" for t in state.transitions)
    drawing = page.locator("#map svg").bounding_box()
    boxes = [box.bounding_box() for box in page.locator(".label rect, .stop rect").all()]
    assert all(drawing["y"] <= box["y"] for box in boxes)
    assert all(box["y"] + box["height"] <= drawing["y"] + drawing["height"] for box in boxes)


@pytest.mark.parametrize("width", [390, 800, 1360])
def test_page_does_not_scroll_sideways(open_page, width):
    page = open_page(CHARGER, viewport={"width": width, "height": 800})
    assert page.evaluate("document.documentElement.scrollWidth <= window.innerWidth")


def test_copy_the_command(open_page):
    page = open_page(permissions=["clipboard-read", "clipboard-write"])
    page.click("#copy")
    expect(page.locator("#copy")).to_have_text("Copied")
    assert page.evaluate("navigator.clipboard.readText()") == (
        "fsmforge generate motor.json --output src/motor"
    )
