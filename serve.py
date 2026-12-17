#!/usr/bin/env python3
"""Serve the study, save responses, and display organizer results."""

import argparse
import base64
import csv
import hmac
import json
import os
import secrets
import tempfile
from contextlib import contextmanager
from http import HTTPStatus
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from threading import Lock
from urllib.parse import urlsplit

from analysis.analyze import DESIGN, FIELDS, PARTICIPANT_ID, TRACKS, validate
from analysis.dashboard import current_analysis
from hosted_storage import GitHubData

ROOT = Path(__file__).resolve().parent
FIRST_SESSION = DESIGN["first_session_number"]
ASSIGNMENT_FIELDS = ["session_number", "track", "slot", "participant_id"]
ASSETS = {
    "/", "/index.html", "/style.css", "/scenarios.js", "/design.js", "/app.js",
    "/analysis.js", "/hosted-config.js",
}


def read_rows(path, fields, delimiter=","):
    try:
        handle = path.open(newline="", encoding="utf-8")
    except FileNotFoundError:
        return []
    with handle:
        reader = csv.DictReader(handle, delimiter=delimiter, strict=True)
        rows = list(reader)
        if reader.fieldnames != fields or any(None in row or None in row.values() for row in rows):
            raise OSError(f"Invalid study storage format in {path}")
        return rows


@contextmanager
def atomic_text(path):
    # Keep the previous file intact if writing the new version fails.
    temp = tempfile.NamedTemporaryFile(mode="w", dir=path.parent, newline="", encoding="utf-8", delete=False)
    try:
        with temp:
            yield temp
            temp.flush()
            os.fsync(temp.fileno())
        Path(temp.name).replace(path)
    finally:
        Path(temp.name).unlink(missing_ok=True)


def write_rows(path, fields, rows, delimiter=","):
    with atomic_text(path) as handle:
        writer = csv.DictWriter(handle, fieldnames=fields, delimiter=delimiter)
        writer.writeheader()
        writer.writerows(rows)


def read_participant_counter(path):
    try:
        value = path.read_text(encoding="utf-8-sig").strip()
    except FileNotFoundError:
        return 0
    if not value.isascii() or not value.isdecimal():
        raise ValueError("The participant counter file must contain a whole number of 0 or higher.")
    return int(value)


def start_session(data_dir, payload):
    track = payload.get("track")
    if track not in TRACKS:
        raise ValueError("Choose a Python experience answer to continue.")
    if payload.get("mode") == "pilot":
        return {"session_number": "", "slot": 1, "participant_id": secrets.token_hex(8)}

    if payload.get("mode") != "study":
        raise ValueError("Open the study page again to start a session.")

    completed = read_rows(data_dir / "responses.csv", FIELDS)
    path = data_dir / "session_numbers.txt"
    issued = read_rows(path, ASSIGNMENT_FIELDS, delimiter="\t")
    known = issued + [row for row in completed if row["mode"] == "study"]
    number = max((int(row["session_number"]) for row in known), default=FIRST_SESSION - 1) + 1
    slot = max((int(row["slot"]) for row in known if row["track"] == track), default=FIRST_SESSION - 1) + 1
    if slot > 999:
        raise ValueError("The study has reached its limit for this track.")

    counter_path = data_dir / "participant_counter.txt"
    counter = read_participant_counter(counter_path)
    # Existing assignments also count as issued if the counter is missing or behind.
    previous_ids = (row["participant_id"] for row in known)
    last_issued = max((int(ident[3:]) for ident in previous_ids if PARTICIPANT_ID.fullmatch(ident)), default=0)
    participant_number = max(counter, last_issued) + 1
    assignment = {
        "session_number": str(number), "track": track, "slot": str(slot),
        "participant_id": f"ID_{participant_number:02d}",
    }
    write_rows(path, ASSIGNMENT_FIELDS, [*issued, assignment], delimiter="\t")
    with atomic_text(counter_path) as handle:
        handle.write(f"{participant_number}\n")
    return {**assignment, "slot": slot}


def save_responses(data_dir, payload):
    submitted = payload.get("rows")
    if (not isinstance(submitted, list) or len(submitted) != 16
            or any(not isinstance(row, dict) or row.keys() != set(FIELDS) for row in submitted)):
        raise ValueError("Expected 16 completed review responses.")
    rows = validate([{key: str(value) for key, value in row.items()} for row in submitted])
    session = rows[0]
    if session["version"] != DESIGN["version"]:
        raise ValueError("This study page is out of date. Ask the organizer to reopen it.")

    path = data_dir / "responses.csv"
    completed = read_rows(path, FIELDS)
    existing = [row for row in completed if row["participant_id"] == session["participant_id"]]
    if existing == rows:
        return {"saved": True}
    if existing:
        raise ValueError("This participant ID already has a saved session.")
    if session["mode"] == "study":
        assignment = {key: session[key] for key in ASSIGNMENT_FIELDS}
        if assignment not in read_rows(data_dir / "session_numbers.txt", ASSIGNMENT_FIELDS, delimiter="\t"):
            raise ValueError("The assigned session is missing. Ask the organizer to check the study files.")

    write_rows(path, FIELDS, [*completed, *rows])
    return {"saved": True}


def session_receipt(secret, session):
    fields = ["mode", *ASSIGNMENT_FIELDS]
    metadata = json.dumps([str(session.get(key, "")) for key in fields]).encode("utf-8")
    return hmac.digest(secret, metadata, "sha256").hex()


POST_ACTIONS = {
    "/api/sessions": (start_session, "Assign study session"),
    "/api/responses": (save_responses, "Save completed study responses"),
}


class StudyHandler(SimpleHTTPRequestHandler):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, directory=ROOT / "participant", **kwargs)

    def send_head(self):
        path = urlsplit(self.path).path
        if path in {"/analyse", "/analyse/"}:
            if not self.allow_analysis():
                return None
            self.path = "/analysis.html"
        elif path not in ASSETS:
            self.send_error(HTTPStatus.NOT_FOUND)
            return None
        return super().send_head()

    def end_headers(self):
        self.send_header("Cache-Control", "no-store")
        if self.server.hosted and self.path in POST_ACTIONS:
            self.send_header("Vary", "Origin")
            if self.headers.get("Origin") == self.server.pages_origin:
                self.send_header("Access-Control-Allow-Origin", self.server.pages_origin)
        super().end_headers()

    def send_json(self, status, data):
        body = json.dumps(data).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        path = urlsplit(self.path).path
        if self.server.hosted and path == "/health":
            self.send_json(HTTPStatus.OK, {"ready": True})
        elif path in {"/api/analysis", "/analyse/data"}:
            self.show_analysis()
        else:
            super().do_GET()

    def allow_analysis(self):
        if not self.server.hosted:
            return True
        password = self.server.dashboard_password
        if not password:
            self.send_error(HTTPStatus.NOT_FOUND)
            return False

        scheme, _, encoded = self.headers.get("Authorization", "").partition(" ")
        if scheme.lower() == "basic":
            try:
                credentials = base64.b64decode(encoded, validate=True)
            except ValueError:
                credentials = b""
            if hmac.compare_digest(credentials, b"organizer:" + password):
                return True

        self.send_response(HTTPStatus.UNAUTHORIZED)
        self.send_header("WWW-Authenticate", 'Basic realm="Study organizer", charset="UTF-8"')
        self.send_header("Content-Length", "0")
        self.end_headers()
        return False

    def show_analysis(self):
        if not self.allow_analysis():
            return
        try:
            if self.server.hosted:
                result = self.server.hosted.apply(
                    lambda directory, _: current_analysis(directory / "responses.csv"), {}, "Read study results",
                )
            else:
                result = current_analysis(self.server.data_dir / "responses.csv")
        except (OSError, csv.Error) as error:
            self.log_error("Unable to read study data: %s", error)
            self.send_json(HTTPStatus.SERVICE_UNAVAILABLE, {"error": "The study results are temporarily unavailable."})
        else:
            self.send_json(HTTPStatus.OK, result)

    def do_OPTIONS(self):
        if (not self.server.hosted or self.path not in POST_ACTIONS
                or self.headers.get("Origin") != self.server.pages_origin):
            self.send_error(HTTPStatus.FORBIDDEN)
            return
        self.send_response(HTTPStatus.NO_CONTENT)
        self.send_header("Access-Control-Allow-Methods", "POST, OPTIONS")
        self.send_header("Access-Control-Allow-Headers", "Content-Type")
        self.end_headers()

    def do_POST(self):
        if self.path not in POST_ACTIONS:
            self.send_error(HTTPStatus.NOT_FOUND)
            return
        origin = self.headers.get("Origin")
        if self.server.hosted and (not origin or origin not in {self.server.pages_origin, self.server.service_origin}):
            self.send_error(HTTPStatus.FORBIDDEN)
            return
        action, message = POST_ACTIONS[self.path]
        try:
            length = int(self.headers.get("Content-Length", "0"))
            if self.headers.get_content_type() != "application/json" or not 0 < length <= 32768:
                raise ValueError
            payload = json.loads(self.rfile.read(length))
            if not isinstance(payload, dict):
                raise ValueError
        except ValueError:
            self.send_json(HTTPStatus.BAD_REQUEST, {"error": "Invalid study request."})
            return

        try:
            with self.server.data_lock:
                if self.server.hosted:
                    result = self.run_hosted_action(action, payload, message)
                else:
                    result = action(self.server.data_dir, payload)
        except ValueError as error:
            self.send_json(HTTPStatus.BAD_REQUEST, {"error": str(error)})
        except (OSError, csv.Error) as error:
            self.log_error("Unable to access study data: %s", error)
            self.send_json(HTTPStatus.INTERNAL_SERVER_ERROR, {
                "error": "The study files could not be accessed. Ask the organizer to check them, then try again.",
            })
        else:
            self.send_json(HTTPStatus.OK, result)

    def run_hosted_action(self, action, payload, message):
        secret = self.server.receipt_secret
        if action is save_responses:
            rows = payload.get("rows")
            receipt = payload.get("receipt")
            if not isinstance(rows, list) or not rows or not isinstance(rows[0], dict) or not isinstance(receipt, str):
                raise ValueError("The study session could not be verified.")
            expected = session_receipt(secret, rows[0])
            if not hmac.compare_digest(receipt.encode("utf-8"), expected.encode("utf-8")):
                raise ValueError("The study session could not be verified.")

        result = self.server.hosted.apply(action, payload, message)
        if action is start_session:
            signed = {**result, "mode": payload["mode"], "track": payload["track"]}
            result["receipt"] = session_receipt(secret, signed)
        return result


class StudyServer(ThreadingHTTPServer):
    request_queue_size = 32

    def __init__(self, port, data_dir, *, hosted=None, pages_origin="", service_origin="",
                 receipt_secret=b"", dashboard_password=b""):
        self.data_dir = data_dir
        self.data_lock = Lock()
        self.hosted = hosted
        self.pages_origin = pages_origin
        self.service_origin = service_origin
        self.receipt_secret = receipt_secret
        self.dashboard_password = dashboard_password
        super().__init__(("0.0.0.0" if hosted else "127.0.0.1", port), StudyHandler)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--port", type=int, default=8000)
    parser.add_argument("--data-dir", type=Path, default=ROOT / "data")
    parser.add_argument("--hosted", action="store_true", help="serve the hosted study and submission API")
    args = parser.parse_args()
    options = {}
    if args.hosted:
        try:
            storage = GitHubData(os.environ.get("STUDY_DATA_REPOSITORY", ""), os.environ.get("STUDY_GITHUB_TOKEN", ""))
        except ValueError as error:
            parser.error(str(error))
        origin = os.environ.get("STUDY_PAGES_ORIGIN", "")
        secret = os.environ.get("STUDY_SESSION_SECRET", "").encode("utf-8")
        if not origin.startswith("https://") or len(secret) < 32:
            parser.error("Set STUDY_PAGES_ORIGIN and a STUDY_SESSION_SECRET of at least 32 bytes.")
        options = {
            "hosted": storage,
            "pages_origin": origin,
            "service_origin": os.environ.get("RENDER_EXTERNAL_URL", "").rstrip("/"),
            "receipt_secret": secret,
            "dashboard_password": os.environ.get("STUDY_ADMIN_PASSWORD", "").encode("utf-8"),
        }
    else:
        args.data_dir.mkdir(parents=True, exist_ok=True)
    with StudyServer(args.port, args.data_dir, **options) as server:
        if args.hosted:
            print(f"Hosted study listening on port {server.server_port}.", flush=True)
        else:
            print(f"Open http://127.0.0.1:{server.server_port}/ to run the study.", flush=True)
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            pass


if __name__ == "__main__":
    main()
