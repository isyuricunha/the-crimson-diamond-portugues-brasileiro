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
    def test_chapters_and_spoilers(self):
        c=build.read("chapters");self.assertEqual(len(c),7)
        for chapter in c:
            page=(build.OUT/build.chapter_path(chapter["chapter"])/"index.html").read_text()
            self.assertNotIn("<details open",page)
            for g in chapter["goals"]:
                self.assertIn('class="fold">'+build.esc(g["solution"]),page)
        home=(build.OUT/"index.html").read_text()
        self.assertNotIn("Fake will", home)
        self.assertIn("fontes/",home)

if __name__=="__main__":
    unittest.main()
