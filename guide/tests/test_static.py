"""Checks independent of the browser or the network; build the site first."""
from copy import deepcopy
from html.parser import HTMLParser
from pathlib import Path
import sys
import unittest
from urllib.parse import unquote, urlsplit

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import build

class Inspect(HTMLParser):
    def __init__(self):
        super().__init__()
        self.ids, self.urls, self.tags = [], [], []
    def handle_starttag(self, tag, attrs):
        a=dict(attrs)
        self.tags.append(tag)
        if "id" in a: self.ids.append(a["id"])
        for key in ["href","src"]:
            if key in a: self.urls.append(a[key])

class Guide(unittest.TestCase):
    def test_routes_and_internal_links(self):
        root=build.OUT.resolve()
        pages={}
        for path in root.rglob("*.html"):
            doc=Inspect();doc.feed(path.read_text())
            self.assertEqual(len(doc.ids), len(set(doc.ids)), path)
            self.assertEqual(doc.tags.count("h1"),1,path)
            pages[path]=doc
        self.assertEqual(len(pages),11)
        for path,doc in pages.items():
            for url in doc.urls:
                p=urlsplit(url)
                if p.scheme or p.netloc:
                    self.assertEqual(p.scheme,"https")
                    continue
                self.assertFalse(p.path.startswith("/"),url)
                target=(path.parent/unquote(p.path)).resolve() if p.path else path
                self.assertTrue(target.is_relative_to(root),url)
                if target.is_dir(): target=target/"index.html"
                self.assertTrue(target.is_file(),(path,url))
                if p.fragment and target in pages:
                    self.assertIn(unquote(p.fragment),pages[target].ids,(path,url))
    def test_verified_variants_are_scoped(self):
        c,cmd,a=map(build.read,["chapters","commands","answers"])
        build.check(c,cmd,a)
        broken=deepcopy(cmd)
        next(v for row in broken if row["chapter"]==2 for v in row["pt_br"] if v["status"]=="gameplay")["text"]="fabricado"
        with self.assertRaisesRegex(ValueError,"observation ledger"):
            build.check(c,broken,a)
        broken=deepcopy(cmd);broken[0]["pt_br"][0].pop("build")
        with self.assertRaisesRegex(ValueError,"missing build"):
            build.check(c,broken,a)
    def test_campaign_outcomes_are_not_interchangeable(self):
        chapters, commands, answers = map(build.read, ["chapters", "commands", "answers"])
        commands_by_id = {cmd["id"]: cmd for cmd in commands}
        expected = [
            ("c2-16", "en", "open side door", "gameplay"),
            ("c5-07", "pt_br", "pegar botao", "rejected"),
            ("c5-07", "pt_br", "pegar botão", "candidate"),
            ("c5-02", "pt_br", "ver tamanhos", "structural"),
            ("c6-05", "pt_br", "cavar com pazinha", "rejected"),
            ("c6-05", "en", "dig with trowel", "gameplay"),
            ("c6-06", "pt_br", "entrar na mina", "rejected"),
            ("c6-06", "en", "enter mine", "gameplay"),
            ("c6-07", "pt_br", "examinar pegadas", "gameplay"),
            ("c7-01", "pt_br", "sim", "gameplay"),
            ("c7-02", "en", "NO", "gameplay"),
            ("c7-03", "pt_br", "pular", "rejected"),
            ("c7-03", "en", "skip", "gameplay"),
            ("c7-04", "en", "NO", "gameplay"),
            ("c7-04", "en", "PASS", "reference"),
            ("c7-14", "pt_br", "botao", "gameplay"),
            ("c7-15", "pt_br", "não", "gameplay"),
            ("c7-15", "pt_br", "nao", "candidate"),
        ]
        for cmd_id, language, text, status in expected:
            with self.subTest(cmd=cmd_id, text=text):
                variants = build.command_variants(commands_by_id[cmd_id])
                self.assertIn((language, text, status), [(lang, v["text"], v["status"]) for lang, v in variants])
        bad = deepcopy(commands)
        changed = next(cmd for cmd in bad if cmd["id"] == "c6-05")["pt_br"][0]
        changed["status"] = "gameplay"
        with self.assertRaisesRegex(ValueError, "campaign ledger"):
            build.check(chapters, bad, answers)
        changed["evidence"] = "evidencias/#v1012-c7-02"
        with self.assertRaisesRegex(ValueError, "evidence anchor"):
            build.check(chapters, bad, answers)

    def test_retests_preserve_the_campaign_results_and_exact_scenes(self):
        source = build.read("commands")
        observed = build.read("retests-v1013")
        layered = deepcopy(source)
        build.add_retests(layered, observed)
        self.assertEqual([{k:v for k,v in row.items() if k != "retests"} for row in layered], source)
        rows = {row["id"]: row for row in layered}
        self.assertEqual(rows["c6-05"]["pt_br"][0]["status"], "rejected")
        self.assertEqual([(v["text"], v["build"], v["status"]) for v in rows["c6-05"]["retests"]],
                         [("cavar com pazinha", "v1.0.13", "gameplay")])
        self.assertEqual([v["text"] for v in rows["c7-04"]["retests"]], ["NO", "PASSAR"])
        self.assertNotIn("retests", rows["c7-15"])
        self.assertIn("sala do depoimento", rows["c7-01"]["retests"][0]["scene"])
        self.assertNotEqual(rows["c7-01"]["scene"], rows["c7-01"]["retests"][0]["scene"])
        self.assertEqual([v["text"] for v in rows["c1-10"]["retests"]], ["ouvir com copo"])
        self.assertIn("lavabo", rows["c1-10"]["retests"][0]["scene"])
        self.assertEqual(rows["c1-10"]["retests"][0]["testedOn"], "release")
        self.assertEqual(rows["c6-05"]["retests"][0]["testedOn"], "candidate")
        self.assertNotIn("retests", rows["c5-10"])
        bad = deepcopy(observed)
        bad["entries"][0]["id"] = "does-not-exist"
        with self.assertRaisesRegex(ValueError, "unknown retest entry"):
            build.add_retests(deepcopy(source), bad)

    def test_public_commands_only_include_observed_working_inputs(self):
        historic = build.read("commands")
        build.add_retests(historic, build.read("retests-v1013"))
        picks = build.read("player-commands")
        public = list(build.player_commands(historic, picks))
        self.assertEqual({row["chapter"] for row in public}, set(range(1, 8)))
        self.assertEqual(public, build.json.loads((build.OUT/"dados"/"comandos.json").read_text()))
        rows = {row["id"]: row for row in public}
        self.assertEqual(rows["c6-05"]["inputs"], [{"language": "pt-BR", "text": "cavar com pazinha"}])
        self.assertEqual(rows["c5-06"]["inputs"], [{"language": "en", "text": "examine liquid"}])
        self.assertEqual([x["language"] for x in rows["c6-02"]["inputs"]], ["pt-BR", "en"])
        bad = deepcopy(picks)
        next(row for row in bad if row["id"] == "c5-07")["picks"] = [
            {"language": "pt_br", "text": "pegar botão", "build": "v1.0.12"}]
        with self.assertRaisesRegex(ValueError, "Unverified"):
            list(build.player_commands(historic, bad))
        newer = deepcopy(historic)
        next(row for row in newer if row["id"] == "c1-01")["pt_br"].append(
            {"text": "FALAR COM KIMI", "status": "rejected", "build": "v1.0.14"})
        with self.assertRaisesRegex(ValueError, "rejected by newer evidence"):
            list(build.player_commands(newer, picks))

    def test_chapters_and_spoilers(self):
        chapters = build.read("chapters")
        self.assertEqual(len(chapters), 7)
        for chapter in chapters:
            doc = (build.OUT/build.chapter_path(chapter["chapter"])/"index.html").read_text()
            self.assertNotRegex(doc, r"<details[^>]*\bopen\b")
            for goal in chapter["goals"]:
                self.assertIn(f'id="{goal["id"]}"', doc)
                self.assertIn(build.esc(goal["hint"]), doc)
                self.assertIn(build.esc(goal["next"]), doc)
                self.assertTrue(goal["steps"])
                for step in goal["steps"]:
                    self.assertIn(f"<li>{build.esc(step)}</li>", doc)
        home = (build.OUT/"index.html").read_text()
        self.assertIn("fontes/", home)
        for search_source in [build.OUT/"index.html", build.OUT/"comandos"/"index.html",
                              *sorted((build.OUT/"dados").glob("*.json"))]:
            for answer in ("testamento falso", "observar aves", "amêndoas confeitadas"):
                self.assertNotIn(answer, search_source.read_text().casefold())

    def test_public_pages_and_datasets_do_not_publish_qa(self):
        docs = list(build.OUT.glob("**/index.html")) + list((build.OUT/"dados").glob("*.json"))
        for path in docs:
            text = path.read_text()
            self.assertNotRegex(text, r"(?i)\bv1\.0\.\d+|aceito em jogo|recusado em jogo|retastes?|retestes?|candidata|testedOn|command-history")
        self.assertEqual({p.name for p in (build.OUT/"dados").iterdir()}, {"busca.json", "comandos.json"})

if __name__=="__main__":
    unittest.main()
