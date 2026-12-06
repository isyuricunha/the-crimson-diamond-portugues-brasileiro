"""Regression tests for the Windows AGS parser dictionary."""
from pathlib import Path
from struct import pack
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from crimson_ags import crypt
from parser_vocab import DICTIONARY, add_words, read_words


def fixture(words):
    payload = bytearray(bytes(DICTIONARY) + pack("<I", len(words)))
    for word, group in words:
        encrypted = crypt(word.encode("cp1252") + b"\0", 1)
        payload.extend(pack("<I", len(encrypted)) + encrypted + pack("<H", group))
    return bytes(payload) + b"SCOMfixture"


class ParserVocabularyTests(unittest.TestCase):
    def test_fieldwork_outdoor_nouns_match_distinct_native_groups(self):
        from parser_vocab import aliases
        source = Path(__file__).resolve().parents[1] / "parser-vocabulary.json"
        import json
        mapping = dict(aliases(json.loads(source.read_text(encoding="utf-8"))))
        for pt, en in {
            "canoa": "canoe", "galpão dos barcos": "boathouse",
            "galpão de jardinagem": "shed", "machado": "axe",
            "prateleiras": "shelf", "beber": "drink", "água": "water",
            "banheira para pássaros": "birdbath", "casinha": "birdhouse",
            "picador de gelo": "ice pick", "furador de gelo": "ice pick",
        }.items():
            self.assertEqual(mapping[pt], en)
        self.assertNotIn("galpão", mapping)
        self.assertNotIn("banheira", mapping)

    def test_accented_aliases_preserve_english_and_unaccented_commands(self):
        original = fixture([("cupboard", 10), ("hat", 11), ("look", 12)])
        profile = {"synonyms": {"cupboard": ["armario", "armário"],
                                "hat": ["chapeu", "chapéu"]},
                   "verbs_with_articles": {"look": ["olhar", "ver"]}}
        result = add_words(original, profile)
        words, end, _ = read_words(result)
        for key, group in {"cupboard":10, "armario":10, "armário":10,
                           "hat":11, "chapeu":11, "chapéu":11,
                           "look":12, "olhar o":12, "ver o":12}.items():
            self.assertEqual(words[key], [group])
        self.assertEqual(result[end:], b"SCOMfixture")
        self.assertEqual(add_words(result, profile), result)

    def test_compound_commands_preserve_original_words_and_are_idempotent(self):
        original = fixture([("size", 638), ("check", 11), ("look", 11)])
        profile = {"synonyms": {}, "verbs_with_articles": {},
                   "compound_commands": [{"original": "size check",
                                          "aliases": ["verificar tamanhos"],
                                          "group": 10000}]}
        result = add_words(original, profile)
        words, end, _ = read_words(result)
        self.assertEqual(words["size"], [638])
        self.assertEqual(words["check"], [11])
        self.assertEqual(words["size check"], [10000])
        self.assertEqual(words["verificar tamanhos"], [10000])
        self.assertEqual(add_words(result, profile), result)
        self.assertEqual(result[end:], b"SCOMfixture")
        with self.assertRaises(ValueError):
            add_words(fixture([("size", 638), ("check", 11), ("other", 10000)]), profile)

    def test_progression_vocabulary_keeps_essential_native_targets(self):
        import json
        profile = json.loads((Path(__file__).resolve().parents[1]
                              / "parser-vocabulary.json").read_text(encoding="utf-8"))
        expected = {"guarda-roupa": "wardrobe", "guarda roupa": "wardrobe",
                    "criado-mudo": "nightstand", "pá": "trowel",
                    "martelo": "hammer", "amostra": "sample",
                    "copo": "glasses", "papel mata-moscas": "fly paper",
                    "rocha": "rocks", "esquerda": "left", "direita": "right",
                    "esfregar": "rub", "destrancar": "unlock",
                    "lavabo": "bathroom", "sabonete": "soap",
                    "sabão": "soap", "espelho": "mirror",
                    "toalha": "towel", "vaso sanitário": "toilet",
                    "diamante": "diamond", "diamantes": "diamond"}
        from parser_vocab import aliases
        mapped = {}
        for alias, target in aliases(profile):
            mapped[alias] = target
        for alias, target in expected.items():
            self.assertEqual(mapped[alias], target)
        self.assertNotEqual(mapped.get("pa"), "trowel")
        self.assertNotEqual(mapped.get("recolher"), "lift")

    def test_lodge_room_aliases_keep_glass_and_drinking_glass_separate(self):
        import json
        from parser_vocab import aliases
        profile = json.loads((Path(__file__).resolve().parents[1]
                              / "parser-vocabulary.json").read_text(encoding="utf-8"))
        mapped = dict(aliases(profile))
        expected = {"garrafas": "bottles", "banquetas": "stools",
                    "quadro": "painting", "balcao": "counter",
                    "balc\u00e3o": "counter", "poltrona": "armchair",
                    "vidro": "glass-paned", "de vidro": "glass-paned",
                    "copo": "glasses", "cartaz": "poster",
                    "bilhar": "billiards", "sala de jantar": "dining room",
                    "cozinha": "kitchen", "estufa": "conservatory",
                    "almofada": "cushion"}
        for alias, target in expected.items():
            self.assertEqual(mapped[alias], target)
        fixture_data = fixture([(target, i + 1) for i, target in
                                enumerate(("glass-paned", "glasses"))])
        subset = {"synonyms": {target: profile["synonyms"][target]
                               for target in ("glass-paned", "glasses")},
                  "verbs_with_articles": {}}
        words, _, _ = read_words(add_words(fixture_data, subset))
        self.assertEqual(words["vidro"], words["glass-paned"])
        self.assertEqual(words["copo"], words["glasses"])
        self.assertNotEqual(words["vidro"], words["copo"])

    def test_dining_room_aliases_preserve_distinct_objects(self):
        import json
        profile = json.loads((Path(__file__).resolve().parents[1]
                              / "parser-vocabulary.json").read_text(encoding="utf-8"))
        targets = ("table", "tablecloth", "towel", "candles", "plants",
                   "sideboard", "decanter", "whisky", "bottles")
        subset = {"synonyms": {t: profile["synonyms"][t] for t in targets},
                  "verbs_with_articles": {}}
        words, _, _ = read_words(add_words(fixture([(t, i + 1)
                             for i, t in enumerate(targets)]), subset))
        for pt, en in {"mesa": "table", "toalha de mesa": "tablecloth",
                       "toalha": "towel", "velas": "candles", "casticais": "candles",
                       "plantas": "plants", "aparador": "sideboard",
                       "garrafa de cristal": "decanter", "garrafa": "bottles",
                       "uisque": "whisky"}.items():
            self.assertEqual(words[pt], words[en])
        self.assertNotEqual(words["toalha"], words["toalha de mesa"])
        self.assertNotEqual(words["garrafa"], words["garrafa de cristal"])

    def test_storage_room_colours_and_light_sources(self):
        import json
        profile = json.loads((Path(__file__).resolve().parents[1]
                             / "parser-vocabulary.json").read_text(encoding="utf-8"))
        targets = ("blue", "green", "lightbulb", "lamp")
        subset = {"synonyms": {t: profile["synonyms"][t] for t in targets},
                  "verbs_with_articles": {}}
        words, _, _ = read_words(add_words(fixture([(t, i + 1)
                             for i, t in enumerate(targets)]), subset))
        for pt, en in {"azul": "blue", "verde": "green", "lampada": "lightbulb",
                       "lâmpada": "lightbulb", "abajur": "lamp",
                       "luminaria": "lamp"}.items():
            self.assertEqual(words[pt], words[en])
        self.assertNotEqual(words["lampada"], words["abajur"])
        self.assertNotEqual(words["azul"], words["verde"])

    def test_collision_does_not_replace_original_word(self):
        original = fixture([("cupboard", 10), ("door", 11), ("armário", 11)])
        with self.assertRaises(ValueError):
            add_words(original, {"synonyms":{"cupboard":["armário"]},
                                 "verbs_with_articles":{}})


if __name__ == "__main__":
    unittest.main()
