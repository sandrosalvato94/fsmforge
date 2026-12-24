"""Graphical interface: a page in the browser that edits the JSON file of a machine.

The server is only for the user of this computer: it listens on the loopback address and
refuses the requests that do not come from its own page.
"""

import json
import secrets
import threading
import webbrowser
from pathlib import Path

from flask import Flask, abort, jsonify, render_template, request
from werkzeug.serving import WSGIRequestHandler, make_server

from fsmforge.checks import find_errors, find_warnings
from fsmforge.description import DescriptionError
from fsmforge.jsonfile import format_machine, parse_machine

HOST = "127.0.0.1"
TOKEN_HEADER = "X-Fsmforge-Token"


class Document:
    """The machine being edited and its file. A new machine can have no file yet."""

    def __init__(self, machine, path=None, content=None):
        self.machine = machine
        self.path = path
        # Bytes of the file when it was read or written, None if it did not exist: they
        # tell if another program changed it in the meantime
        self.content = content
        self._lock = threading.Lock()

    def save(self, machine, path, overwrite):
        """Write the file, unless this would delete the changes of another program.

        Return False if the file was not written for this reason.
        """
        content = format_machine(machine).encode()
        with self._lock:
            known = self.content if path == self.path else None
            found = path.read_bytes() if path.exists() else None
            if found is not None and found != known and not overwrite:
                return False
            path.write_bytes(content)
            self.machine, self.path, self.content = machine, path, content
        return True


def create_app(document):
    """Return the web application that edits a document."""
    app = Flask(__name__)
    # Another site could give its own name to this address (DNS rebinding)
    app.config["TRUSTED_HOSTS"] = [HOST, "localhost"]
    token = secrets.token_urlsafe(32)

    @app.before_request
    def refuse_other_sites():
        if request.method in ("GET", "HEAD"):
            return
        origin = request.headers.get("Origin")
        if origin is not None and origin != request.host_url.rstrip("/"):
            abort(403)
        if not secrets.compare_digest(
            request.headers.get(TOKEN_HEADER, "").encode(), token.encode()
        ):
            abort(403)

    @app.after_request
    def protect_page(response):
        response.headers["Content-Security-Policy"] = "default-src 'self'; frame-ancestors 'none'"
        response.headers["Cache-Control"] = "no-store"
        return response

    @app.errorhandler(DescriptionError)
    def report_description_error(error):
        return jsonify(error=str(error)), 400

    @app.errorhandler(OSError)
    def report_file_error(error):
        return jsonify(error=str(error)), 500

    @app.get("/")
    def page():
        return render_template("index.html", token=token)

    @app.get("/machine")
    def machine():
        return jsonify(
            machine=json.loads(format_machine(document.machine)), path=_path_text(document.path)
        )

    @app.post("/check")
    def check():
        model = _model(request.get_json())
        errors = find_errors(model)
        return jsonify(errors=errors, warnings=[] if errors else find_warnings(model))

    @app.post("/save")
    def save():
        data = request.get_json()
        model = _model(data["machine"])
        path = document.path or _new_path(data["name"])
        saved = document.save(model, path, data["overwrite"])
        return jsonify(saved=saved, path=_path_text(path))

    return app


def create_server(document):
    """Return the server of the page, already listening on a free port."""
    # Port 0: the system chooses it
    return make_server(HOST, 0, create_app(document), threaded=True, request_handler=_SilentHandler)


def serve(document, open_browser=True):
    """Show the page and answer it until Ctrl+C."""
    server = create_server(document)
    url = f"http://{HOST}:{server.port}/"
    print(f"{url}\nKeep this window open while you use the page. Ctrl+C to stop.", flush=True)
    if open_browser:
        webbrowser.open(url)
    # Ctrl+C makes it return
    server.serve_forever()


class _SilentHandler(WSGIRequestHandler):
    """Does not print a line for each request."""

    def log_request(self, code="-", size="-"):
        pass


def _model(data):
    return parse_machine(json.dumps(data))


def _new_path(name):
    """Return the path of a new file, which can only be in the current directory."""
    # The colon would write in another drive or in a hidden stream of a file
    if Path(name).name != name or ":" in name or Path(name).suffix.lower() != ".json":
        raise DescriptionError(f"'{name}': write only a file name that ends with .json")
    return Path(name)


def _path_text(path):
    return None if path is None else str(path)
