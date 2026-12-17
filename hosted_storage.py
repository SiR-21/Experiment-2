"""Commit hosted study data to a private GitHub repository."""

import base64
import json
import re
from pathlib import Path
from tempfile import TemporaryDirectory
from urllib.error import HTTPError
from urllib.parse import quote
from urllib.request import Request, urlopen


class GitHubData:
    files = {"responses.csv", "session_numbers.txt", "participant_counter.txt"}

    def __init__(self, repository, token):
        if not re.fullmatch(r"[\w.-]+/[\w.-]+", repository, flags=re.ASCII) or not token:
            raise ValueError("Set STUDY_DATA_REPOSITORY and STUDY_GITHUB_TOKEN for hosted collection.")
        self.url = f"https://api.github.com/repos/{repository}"
        self.token = token

    def request(self, path, method="GET", payload=None):
        body = json.dumps(payload).encode("utf-8") if payload is not None else None
        request = Request(self.url + path, data=body, method=method, headers={
            "Accept": "application/vnd.github+json",
            "Authorization": f"Bearer {self.token}",
            "Content-Type": "application/json",
            "User-Agent": "diff-review-study",
        })
        with urlopen(request, timeout=15) as response:
            return json.load(response)

    def apply(self, action, payload, message):
        for _ in range(3):
            repo = self.request("")
            if not repo["private"]:
                raise OSError("Hosted study data requires a private GitHub repository.")
            ref_path = "/git/ref/heads/" + quote(repo["default_branch"], safe="/")
            parent = self.request(ref_path)["object"]["sha"]
            base_tree = self.request(f"/git/commits/{parent}")["tree"]["sha"]
            tree = self.request(f"/git/trees/{base_tree}")["tree"]

            with TemporaryDirectory() as directory:
                root = Path(directory)
                originals = {}
                for item in tree:
                    name = item["path"]
                    if name in self.files:
                        blob = self.request(f"/git/blobs/{item['sha']}")
                        originals[name] = base64.b64decode(blob["content"])
                        (root / name).write_bytes(originals[name])

                result = action(root, payload)
                changes = []
                for name in sorted(self.files):
                    path = root / name
                    if path.is_file():
                        data = path.read_bytes()
                        if data != originals.get(name):
                            changes.append({
                                "path": name, "mode": "100644", "type": "blob",
                                "content": data.decode("utf-8"),
                            })

            if not changes:
                return result
            new_tree = self.request("/git/trees", "POST", {"base_tree": base_tree, "tree": changes})
            commit = self.request("/git/commits", "POST", {
                "message": message, "tree": new_tree["sha"], "parents": [parent],
            })
            try:
                self.request(ref_path.replace("/git/ref/", "/git/refs/", 1), "PATCH", {
                    "sha": commit["sha"], "force": False,
                })
            except HTTPError as error:
                if error.code not in {409, 422} or self.request(ref_path)["object"]["sha"] == parent:
                    raise
                # Re-run the action against the latest commit after overlapping writes.
                continue
            return result
        raise OSError("The study data changed during this request. Try again.")
