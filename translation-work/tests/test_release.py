from hashlib import sha256
from io import BytesIO
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch
from urllib.parse import parse_qs, urlsplit
from zipfile import ZipFile

WORK = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(WORK))
from build import COVERAGE, OVERRIDES, WINDOWS_FILES, coverage
from catalog import SOURCE_BUILD
from sources import update
from toolkit import apply, load
import transactions as txn
from crimson_ags import PATCH
from release import ASSET, LAUNCHER, Client, REPO, changes, publish
from workspace import canonical_json


class GitHub:
    def __init__(self):
        self.tags = {}
        self.releases = {}
        self.calls = []
        self.head = None
        self.fail_upload = False
        self.asset_name = ASSET

    def __call__(self, request):
        parsed = urlsplit(request.full_url)
        prefix = f"/repos/{REPO}"
        assert parsed.path.startswith(prefix)
        path = parsed.path[len(prefix):]
        method = request.method
        self.calls.append((method, parsed.netloc, path, parsed.query))
        status = 200
        if method == "GET" and path == "":
            payload = {"full_name": REPO, "default_branch": "main"}
        elif method == "GET" and path == "/branches/main":
            payload = {"commit": {"sha": self.head}}
        elif method == "GET" and path == "/releases":
            payload = list(self.releases.values())
        elif method == "GET" and path.startswith("/git/ref/tags/"):
            tag = path.rsplit("/", 1)[-1]
            if tag not in self.tags:
                return 404, b"{}"
            payload = {"object": {"type": "commit", "sha": self.tags[tag]}}
        elif method == "POST" and path == "/git/refs":
            payload = json.loads(request.data)
            tag = payload["ref"].rsplit("/", 1)[-1]
            assert tag not in self.tags
            self.tags[tag] = payload["sha"]
            status = 201
        elif method == "POST" and path == "/releases":
            payload = json.loads(request.data)
            assert payload["draft"]
            number = len(self.releases) + 1
            payload.update(id=number, assets=[])
            self.releases[number] = payload
            status = 201
        else:
            parts = path.split("/")
            assert parts[1] == "releases"
            payload = self.releases[int(parts[2])]
            if method == "POST":
                assert parsed.netloc == "uploads.github.com"
                assert parse_qs(parsed.query) == {"name": [self.asset_name]}
                assert not payload["assets"]
                if self.fail_upload:
                    self.fail_upload = False
                    return 503, b"{}"
                if self.asset_name == LAUNCHER:
                    assert request.data == b"MZ mock launcher"
                else:
                    with ZipFile(BytesIO(request.data)) as zipped:
                        assert zipped.namelist() == [PATCH]
                asset = {"name": self.asset_name, "state": "uploaded", "size": len(request.data),
                         "digest": "sha256:" + sha256(request.data).hexdigest()}
                payload["assets"].append(asset)
                return 201, canonical_json(asset)
            if method == "PATCH":
                payload.update(json.loads(request.data))
        return status, canonical_json(payload)


class ReleaseTests(unittest.TestCase):
    def git(self, *args):
        return subprocess.check_output(["git", "-C", str(self.root), *args]).decode().strip()

    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.root = Path(directory.name)
        self.git("init", "-q")
        self.git("config", "core.autocrlf", "false")
        self.git("config", "user.name", "Fixture")
        self.git("config", "user.email", "fixture@example.invalid")
        self.server = GitHub()
        self.client = Client("fixture-token", self.server, lambda _: None)

    def write(self, name, data):
        path = self.root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)

    def commit_build(self, data, text="fixture"):
        source = canonical_json({"schema": 1, "source_build": SOURCE_BUILD,
            "resources": {"game28.dta": "a"*64, "room1.crm": "b"*64},
            "records": [{"key": "fixture", "asset": "game28.dta", "row": 0,
                         "EN": "Fixture", "category": "dialogue", "context": {}}]})
        from build import build
        from toolkit import source_checks
        with txn.lock(self.root):
            current = load(self.root) if (self.root / WORK / "manifest.json").exists() else None
            update(self.root, source, current, 500, False)
        info, records, _, _ = load(self.root)
        payload = self.root / "payload.json"
        payload.write_bytes(canonical_json({"catalog_sha256": info["catalog_sha256"],
            "entries": [{"id": records[0]["id"], "PTBR": text + " " + data.decode()}]}))
        apply(self.root, payload, replace=True)
        payload.unlink()
        build(self.root, load, source_checks)
        self.write(".gitignore", b".translation-state/\n")
        self.write("LICENSE", b"not an attachment")
        if not (self.root / COVERAGE).exists():
            self.write(COVERAGE, canonical_json(coverage(["Fixture"])))
        self.git("add", ".")
        self.git("commit", "-qm", "fixture output")
        self.server.head = self.git("rev-parse", "HEAD")
        return self.server.head

    def run_publish(self, sha):
        return publish(self.root, self.client, sha, "refs/heads/main")

    def test_first_release_then_next_and_unchanged(self):
        first = self.commit_build(b"native v1")
        self.assertEqual(self.run_publish(first)["tag"], "v1.0.0")
        self.assertEqual(self.server.calls[0], ("GET", "api.github.com", "", ""))
        self.assertEqual(self.run_publish(first)["status"], "unchanged")
        second = self.commit_build(b"native v2", "fixture updated")
        self.assertEqual(self.run_publish(second)["tag"], "v1.0.1")
        notes = self.server.releases[2]["body"]
        self.assertIn("Diálogos", notes)
        self.assertIn("v1.0.0...v1.0.1", notes)
        self.assertIn("https://discord.gg/uFEwSMwUYb", notes)
        self.assertLess(notes.index("Download"), notes.index("Comunidade"))
        self.assertEqual([r["assets"][0]["name"] for r in self.server.releases.values()],
                         [ASSET, ASSET])

    def test_readme_only_and_native_only(self):
        sha = self.commit_build(b"original")
        self.run_publish(sha)
        self.write("README.md", b"Evergreen documentation")
        self.git("add", "README.md")
        self.git("commit", "-qm", "documentation")
        self.server.head = self.git("rev-parse", "HEAD")
        self.assertEqual(self.run_publish(self.server.head)["status"], "unchanged")
        from release import notes
        body = notes("v1.0.1", "v1.0.0", [], "1.10v6")
        self.assertIn("mesmos textos", body)
        self.assertIn("PTBR.tra", body)

    def test_release_when_only_windows_package_changes(self):
        first = self.commit_build(b"original")
        self.run_publish(first)
        tra = (self.root / "PTBR" / PATCH).read_bytes()
        self.write(OVERRIDES, b"{}")
        for name in WINDOWS_FILES:
            self.write(f"PTBR/{name}", b"fixture for the Windows package")
        self.server.asset_name = LAUNCHER
        second = self.commit_build(b"original")
        self.assertEqual((self.root / "PTBR" / PATCH).read_bytes(), tra)
        with patch("release.compile_launcher", return_value=b"MZ mock launcher") as compile_launcher:
            self.assertEqual(self.run_publish(second)["tag"], "v1.0.1")
            self.assertEqual(set(compile_launcher.call_args.args[0]), WINDOWS_FILES | {PATCH})
            self.assertIn(LAUNCHER, self.server.releases[2]["body"])
            self.assertEqual(self.run_publish(second)["status"], "unchanged")
            compile_launcher.assert_called_once()

    def test_untranslated_keys_block_before_github_requests(self):
        self.commit_build(b"original")
        self.write(COVERAGE, canonical_json(coverage(["Fixture", "Missing visible text"])))
        self.git("add", COVERAGE)
        self.git("commit", "-qm", "expand required text coverage")
        self.server.head = self.git("rev-parse", "HEAD")
        with self.assertRaisesRegex(ValueError, "1 chaves obrigatórias sem tradução"):
            self.run_publish(self.server.head)
        self.assertEqual(self.server.calls, [])

    def test_missing_coverage_blocks_before_github_requests(self):
        self.commit_build(b"original")
        self.git("rm", COVERAGE)
        self.git("commit", "-qm", "remove required text coverage")
        self.server.head = self.git("rev-parse", "HEAD")
        with self.assertRaisesRegex(ValueError, "inventário de cobertura ausente"):
            self.run_publish(self.server.head)
        self.assertEqual(self.server.calls, [])

    def test_resume_interrupted_draft(self):
        sha = self.commit_build(b"native v1")
        self.server.fail_upload = True
        with self.assertRaisesRegex(ValueError, "HTTP 503"):
            self.run_publish(sha)
        self.assertTrue(self.server.releases[1]["draft"])
        self.assertEqual(self.run_publish(sha)["tag"], "v1.0.0")
        self.assertEqual(len(self.server.releases), 1)
        self.assertEqual(len(self.server.tags), 1)

    def test_stale_remote_and_nonancestor(self):
        sha = self.commit_build(b"native v1")
        self.server.head = "f" * 40
        with self.assertRaisesRegex(ValueError, "HEAD da branch"):
            self.run_publish(sha)
        self.server.head = sha
        self.run_publish(sha)
        second = self.commit_build(b"native v2")
        self.server.tags["v1.0.0"] = "e" * 40
        with self.assertRaisesRegex(ValueError, "merge-base"):
            self.run_publish(second)

    def test_unexpected_asset_fails_closed(self):
        sha = self.commit_build(b"native v1")
        self.run_publish(sha)
        self.server.releases[1]["assets"].append({"name": "LICENSE"})
        with self.assertRaisesRegex(ValueError, "anexos inesperados"):
            self.run_publish(sha)

    def test_http_errors_and_retry(self):
        for code in (401, 403, 404):
            client = Client("fixture", lambda request: (code, b"{}"))
            with self.assertRaisesRegex(ValueError, f"HTTP {code}"):
                client.request("GET")
        responses = iter([(429, b"{}"), (503, b"{}"), (200, b'{"ok":true}')])
        waits = []
        client = Client("fixture", lambda _: next(responses), waits.append)
        self.assertEqual(client.request("GET"), {"ok": True})
        self.assertEqual(waits, [1, 2])

    def test_change_categories_fall_back(self):
        rows = {"x": {"EN": "x", "PTBR": "fixture", "category": "unknown"}}
        self.assertIn("Outros textos", changes({}, rows)[0])
        self.assertEqual(changes(rows, rows), [])
