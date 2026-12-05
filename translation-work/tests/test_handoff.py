from hashlib import sha256
import json
from pathlib import Path
import re
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

WORK = Path(__file__).resolve().parents[1]
ROOT = WORK.parent
sys.path.insert(0, str(WORK))

from consent import CONSENT_LINE, REQUIRED_PERMISSION, verify_pr_consent
from doctor import check_receipts, doctor
from toolkit import load, source_checks
from workspace import canonical_json, canonical_text


class HandoffTests(unittest.TestCase):
    def test_license_and_evergreen_copy(self):
        license_bytes = canonical_text((ROOT/"LICENSE").read_bytes())
        self.assertEqual(sha256(license_bytes).hexdigest(),
                         "e66c269d4819aaab34b49ef5220c4ddab6756f21bb5180761a4eb8561f2b7bbd")
        permission = (ROOT/"GAME-DEVELOPER-PERMISSION.md").read_text(encoding="utf-8")
        self.assertIn("Julia Minamata", permission)
        self.assertIn("royalty-free", permission)
        self.assertIn("unapproved third-party contributions", permission)
        page = (ROOT/"README.md").read_text(encoding="utf-8")
        for tag in (None, "v1.0.0", "v1.0.1", "v1.0.9"):
            self.assertIn("/the-crimson-diamond-portugues-brasileiro/releases)", page)
            self.assertIn("quando disponível", page)
            self.assertNotIn("releases/latest", page)
        self.assertIn('alt="Arte oficial de The Crimson Diamond"', page)
        self.assertIn("1098770/header.jpg", page)
        for part in ("./LICENSE", "./GAME-DEVELOPER-PERMISSION.md", "./CONTRIBUTING.md",
                     "https://discord.gg/uFEwSMwUYb", "pix@yuricunha.com"):
            self.assertIn(part, page)
        self.assertNotRegex(page, r"JSONL|manifesto|SHA-256|translation-work|release-state")
        self.assertLess(page.index("## 📦 Download"), page.index("pix@yuricunha.com"))
        self.assertFalse(forbidden_public_voice(page))
        self.assertTrue(forbidden_public_voice("Tradução concluída e testada por Yuri."))
        self.assertTrue(forbidden_public_voice("Traduzido por " + "Co" + "dex"))
        self.assertFalse(forbidden_public_voice("Manutenção — Yuri Cunha."))
        workflow = (ROOT/".github/workflows/release.yml").read_text(encoding="utf-8")
        self.assertIn("'PTBR/**'", workflow)
        self.assertIn("verify-release", workflow)
        self.assertIn("unittest discover -s translation-work/tests -v", workflow)
        self.assertIn("translation-work/release.py", workflow)
        self.assertIn("contents: write", workflow)
        self.assertNotIn("toolkit.py build", workflow)
        self.assertNotIn("'EN/**'", workflow)
        self.assertNotIn("'translation-work/translations/**'", workflow)

    def test_consent_requires_author_and_matching_record(self):
        pull = {"number": 1, "user": {"login": "author"}, "head": {"sha": "abc"},
                "html_url": "https://github.com/example/fixture/pull/1",
                "body": "- [ ] " + CONSENT_LINE}
        with TemporaryDirectory() as temp:
            root = Path(temp)
            self.assertFalse(verify_pr_consent(pull, root)[0])
            pull["body"] = pull["body"].replace("[ ]", "[x]")
            self.assertFalse(verify_pr_consent(pull, root)[0])
            record = root/"translation-work/contributor-consents/PR-1.json"
            record.parent.mkdir(parents=True)
            consent = {"identity": "author", "pull_request": "https://github.com/example/fixture/pull/1",
                       "permission": REQUIRED_PERMISSION, "affirmative": True,
                       "scope": "original contributions in this pull request"}
            record.write_bytes(canonical_json(consent))
            self.assertTrue(verify_pr_consent(pull, root)[0])
            record.write_bytes(canonical_json({**consent, "identity": "other"}))
            self.assertFalse(verify_pr_consent(pull, root)[0])

    def test_git_lf_and_native_tamper(self):
        with TemporaryDirectory() as temp:
            root = Path(temp)
            shutil.copyfile(ROOT/".gitattributes", root/".gitattributes")
            shutil.copytree(ROOT/"EN", root/"EN")
            shutil.copytree(WORK/"translations", root/"translation-work/translations")
            for path in WORK.iterdir():
                if path.is_file() and path.suffix in {".py", ".json"}:
                    raw = canonical_text(path.read_bytes())
                    (root/"translation-work"/path.name).write_bytes(raw.replace(b"\n", b"\r\n"))
            def git(*args):
                return subprocess.check_output(["git","-C",str(root),*args])
            git("init","-q")
            git("config","core.autocrlf","true")
            git("add",".")
            for name in ("translation-work/engine-shapes.json", "translation-work/toolchain.json",
                         "translation-work/runtime-support.json", "EN/crimson-english.json"):
                blob = git("show",":"+name)
                expected = (ROOT/name).read_bytes()
                self.assertEqual(blob, expected if name.startswith("EN/") else canonical_text(expected))
                (root/name).write_bytes(blob)
            check_receipts(root)
            data = root/"translation-work/engine-shapes.json"
            before = data.read_bytes()
            data.write_bytes(before.replace(b"24742677", b"24742678"))
            with self.assertRaisesRegex(ValueError, "checksum divergente"):
                check_receipts(root)
            data.write_bytes(before)
            source = root/"EN/crimson-english.json"
            source.write_bytes(source.read_bytes() + b"\r\n")
            with self.assertRaisesRegex(ValueError, "checksum"):
                source_checks(root,load(root)[0])

    def test_arm_profile_diagnostics_and_read_only(self):
        def fingerprint_tree():
            return {p: (p.stat().st_mtime_ns,p.stat().st_size) for p in (ROOT/"EN").rglob("*")
                    if p.is_file()}
        before = fingerprint_tree()
        with patch("doctor.platform.system", return_value="Linux"), patch(
            "doctor.platform.machine", return_value="aarch64"
        ), patch("doctor.platform.freedesktop_os_release", return_value={"ID":"ubuntu","VERSION_ID":"24.04"}):
            self.assertEqual(doctor(ROOT, load, source_checks)["fixture"], "passed")
        self.assertEqual(fingerprint_tree(), before)
        with patch("doctor.platform.machine", return_value="x86_64"):
            with self.assertRaisesRegex(ValueError, "arquitetura"):
                doctor(ROOT, load, source_checks)
        with patch("doctor.sys.version_info", (3, 9)):
            with self.assertRaisesRegex(ValueError, "runtime"):
                doctor(ROOT, load, source_checks)


def forbidden_public_voice(text):
    names = ("Co"+"dex", "Chat"+"GPT", "Sa"+"yuri", "El"+"la")
    assistant = re.compile(r"\b(?:" + "|".join(names) + r")\b", re.I)
    personal_attribution = re.compile(r"\b(?:traduzid[oa]|testad[oa]|revisad[oa])\s+por\s+Yuri\b",re.I)
    return bool(assistant.search(text) or personal_attribution.search(text))
