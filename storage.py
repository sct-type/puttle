"""Where the scores CSV lives.

Each game has its own CSV, data/<game id>.csv.

GitHubStore keeps those files in the GitHub repo and commits every change
through the GitHub API. It works the same on your laptop and on Streamlit
Community Cloud, whose own disk is wiped on every restart.

LocalStore writes the file on this computer. Use it when there is no GitHub
token yet. The file is tracked by git, so commit and push it yourself.
"""
import base64
import time
from pathlib import Path

import requests

API = "https://api.github.com"


class StoreError(Exception):
    pass


class LocalStore:
    kind = "local"

    def __init__(self, folder):
        self.folder = Path(folder)

    def describe(self):
        return f"Saved on this computer in {self.folder.name}/."

    def read(self, name):
        path = self.folder / name
        return path.read_text() if path.exists() else ""

    def update(self, name, change, message):
        """change(text) -> new text. Writes the result."""
        self.folder.mkdir(parents=True, exist_ok=True)
        (self.folder / name).write_text(change(self.read(name)))


class ReadOnlyStore(LocalStore):
    kind = "read-only"

    def describe(self):
        return "Read-only. Add a GitHub token in Streamlit secrets to save scores here."

    def update(self, name, change, message):
        raise StoreError("This copy cannot save. Add a [github] token in Streamlit secrets.")


class GitHubStore:
    kind = "github"

    def __init__(self, token, repo, folder="data", branch="main"):
        self.repo, self.folder, self.branch = repo, folder.strip("/"), branch
        self.session = requests.Session()
        self.session.headers.update({"Authorization": f"Bearer {token}",
                                     "Accept": "application/vnd.github+json",
                                     "X-GitHub-Api-Version": "2022-11-28"})

    def describe(self):
        return f"Saved to GitHub: {self.repo}/{self.folder} ({self.branch})."

    def _url(self, name):
        return f"{API}/repos/{self.repo}/contents/{self.folder}/{name}"

    def _get(self, name):
        """(text, sha). sha is None when the file does not exist yet."""
        url = self._url(name)
        r = self.session.get(url, params={"ref": self.branch}, timeout=20)
        if r.status_code == 404:
            return "", None
        if r.status_code != 200:
            raise StoreError(f"GitHub read failed ({r.status_code}): {r.json().get('message', r.text)[:200]}")
        body = r.json()
        if body.get("content") is None or body.get("encoding") != "base64" or body.get("size", 0) > 900_000:
            raw = self.session.get(url, params={"ref": self.branch}, timeout=20,
                                   headers={"Accept": "application/vnd.github.raw+json"})
            return raw.text, body["sha"]
        return base64.b64decode(body["content"]).decode("utf-8"), body["sha"]

    def read(self, name):
        return self._get(name)[0]

    def update(self, name, change, message, attempts=3):
        """Read, change, write. Retries if someone else wrote in between."""
        for i in range(attempts):
            text, sha = self._get(name)
            payload = {"message": message, "branch": self.branch,
                       "content": base64.b64encode(change(text).encode("utf-8")).decode("ascii")}
            if sha:
                payload["sha"] = sha
            r = self.session.put(self._url(name), json=payload, timeout=30)
            if r.status_code in (200, 201):
                return
            if r.status_code in (409, 422) and i < attempts - 1:
                time.sleep(1 + i)
                continue
            raise StoreError(f"GitHub save failed ({r.status_code}): {r.json().get('message', r.text)[:200]}")
