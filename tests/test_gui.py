"""Tests of the server of the graphical interface, without a browser."""

import json
import re
from pathlib import Path

import pytest
from machines import MOTOR

from fsmforge import gui
from fsmforge.cli import main
from fsmforge.gui import Document, create_app
from fsmforge.jsonfile import format_machine
from fsmforge.model import MachineModel, StateModel

MOTOR_TEXT = format_machine(MOTOR)


@pytest.fixture(autouse=True)
def empty_directory(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)


def open_document(name="motor.json"):
    Path(name).write_bytes(MOTOR_TEXT.encode())
    return Document(MOTOR, Path(name), MOTOR_TEXT.encode())


class Page:
    """What the page does: it reads the token and sends it with every request."""

    def __init__(self, document):
        self.client = create_app(document).test_client()
        text = self.client.get("/").get_data(as_text=True)
        self.headers = {"X-Fsmforge-Token": re.search(r'token" content="([^"]+)"', text)[1]}

    def post(self, address, data, **headers):
        return self.client.post(address, json=data, headers=self.headers | headers)

    def save(self, machine=MOTOR, name=None, overwrite=False):
        data = {
            "machine": json.loads(format_machine(machine)),
            "name": name,
            "overwrite": overwrite,
        }
        return self.post("/save", data)


def test_machine_is_sent_to_the_page():
    answer = Page(open_document()).client.get("/machine").get_json()
    assert answer == {"machine": json.loads(MOTOR_TEXT), "path": "motor.json"}


@pytest.mark.parametrize("name", ["style.css", "map.js", "app.js", "icon.svg"])
def test_files_of_the_page_are_installed(name):
    page = Page(open_document())
    assert f"/static/{name}" in page.client.get("/").get_data(as_text=True)
    assert page.client.get(f"/static/{name}").status_code == 200


def test_checks():
    page = Page(open_document())
    machine = json.loads(MOTOR_TEXT)
    assert page.post("/check", machine).get_json() == {"errors": [], "warnings": []}

    machine["states"].append({"name": "service", "transitions": []})
    assert page.post("/check", machine).get_json() == {
        "errors": [],
        "warnings": ["state 'service': not reachable from the initial state"],
    }
    machine["initial"] = None
    assert page.post("/check", machine).get_json() == {
        "errors": ["no initial state"],
        "warnings": [],
    }


def test_save():
    page = Page(open_document())
    # A machine with errors can be saved
    changed = MachineModel("motor", (StateModel("idle"),))
    assert page.save(changed).get_json() == {"saved": True, "path": "motor.json"}
    assert Path("motor.json").read_bytes() == format_machine(changed).encode()
    # The file has just been written by the page itself
    assert page.save().get_json()["saved"]
    assert Path("motor.json").read_bytes() == MOTOR_TEXT.encode()


def test_changes_of_another_program_are_not_lost():
    page = Page(open_document())
    Path("motor.json").write_text("changed", encoding="utf-8")
    assert page.save().get_json() == {"saved": False, "path": "motor.json"}
    assert Path("motor.json").read_text(encoding="utf-8") == "changed"
    assert page.save(overwrite=True).get_json()["saved"]
    assert Path("motor.json").read_bytes() == MOTOR_TEXT.encode()


def test_file_deleted_in_the_meantime_is_written_again():
    page = Page(open_document())
    Path("motor.json").unlink()
    assert page.save().get_json()["saved"]
    assert Path("motor.json").exists()


def test_new_file():
    document = Document(MachineModel("machine", ()))
    page = Page(document)
    assert page.client.get("/machine").get_json()["path"] is None
    Path("old.json").write_text("old", encoding="utf-8")
    assert not page.save(name="old.json").get_json()["saved"]
    assert page.save(name="new.json").get_json() == {"saved": True, "path": "new.json"}
    assert Path("new.json").read_bytes() == MOTOR_TEXT.encode()
    assert Path("old.json").read_text(encoding="utf-8") == "old"
    assert page.client.get("/machine").get_json()["path"] == "new.json"


@pytest.mark.parametrize("name", ["", "motor", "motor.py", "../motor.json", "a/b.json", "C:x.json"])
def test_wrong_name_of_a_new_file(name):
    answer = Page(Document(MachineModel("machine", ()))).save(name=name)
    assert answer.status_code == 400
    assert "write only a file name that ends with .json" in answer.get_json()["error"]
    assert list(Path().iterdir()) == []


def test_file_that_cannot_be_written():
    answer = Page(Document(MOTOR, Path("missing/motor.json"))).save()
    assert answer.status_code == 500
    assert "missing" in answer.get_json()["error"]


def test_wrong_structure():
    answer = Page(open_document()).post("/check", {"format": 1})
    assert answer.status_code == 400
    assert "machine: missing field 'name'" in answer.get_json()["error"]


@pytest.mark.parametrize(
    ("headers", "status"),
    [
        ({"Origin": "http://localhost"}, 200),
        ({"Origin": "http://example.com"}, 403),
        ({"Origin": "null"}, 403),
        ({"X-Fsmforge-Token": "wrong"}, 403),
        ({"X-Fsmforge-Token": ""}, 403),
        ({"Host": "example.com"}, 400),
    ],
)
def test_requests_of_other_sites_are_refused(headers, status):
    page = Page(open_document())
    assert page.post("/check", json.loads(MOTOR_TEXT), **headers).status_code == status


def test_page_is_not_shown_to_other_sites():
    client = create_app(open_document()).test_client()
    assert client.get("/", headers={"Host": "example.com"}).status_code == 400
    assert "frame-ancestors 'none'" in client.get("/").headers["Content-Security-Policy"]


@pytest.fixture
def served(monkeypatch):
    """Documents that the command would show, without starting the server."""
    calls = []
    monkeypatch.setattr(
        gui, "serve", lambda document, open_browser: calls.append((document, open_browser))
    )
    return calls


def test_command_with_an_existing_file(served):
    open_document()
    assert main(["gui", "motor.json"]) == 0
    ((document, open_browser),) = served
    assert (document.machine, document.path) == (MOTOR, Path("motor.json"))
    assert document.content == MOTOR_TEXT.encode()
    assert open_browser


def test_command_with_a_new_file(served):
    assert main(["gui", "pump.json", "--no-browser"]) == 0
    ((document, open_browser),) = served
    assert document.machine == MachineModel("pump", ())
    assert (document.path, document.content) == (Path("pump.json"), None)
    assert not open_browser
    assert not Path("pump.json").exists()


def test_command_without_a_file(served):
    assert main(["gui"]) == 0
    assert served[0][0].path is None


@pytest.mark.parametrize(
    ("name", "content", "expected"),
    [
        ("motor.py", "", "motor.py: only JSON files (.json) can be edited"),
        ("motor.json", "{", "motor.json, line 1: "),
        ("motor.json", "{}", "motor.json: machine: missing field 'format'"),
        (
            "motor.json",
            (
                '{"format": 1, "name": "motor", "initial": null, "states": ['
                '{"name": "idle", "transitions": []}, {"name": "idle", "transitions": []}]}'
            ),
            "motor.json: state 'idle': defined more than once",
        ),
    ],
)
def test_command_errors(served, capsys, name, content, expected):
    Path(name).write_text(content, encoding="utf-8")
    assert main(["gui", name]) == 1
    assert capsys.readouterr().err.startswith(f"error: {expected}")
    assert served == []


@pytest.mark.parametrize("open_browser", [True, False])
def test_address_is_local_and_the_browser_is_optional(monkeypatch, capsys, open_browser):
    opened = []
    monkeypatch.setattr(gui.webbrowser, "open", opened.append)
    monkeypatch.setattr("werkzeug.serving.BaseWSGIServer.serve_forever", lambda self: None)
    gui.serve(open_document(), open_browser)
    url = capsys.readouterr().out.splitlines()[0]
    assert re.fullmatch(r"http://127\.0\.0\.1:\d+/", url)
    assert opened == ([url] if open_browser else [])
