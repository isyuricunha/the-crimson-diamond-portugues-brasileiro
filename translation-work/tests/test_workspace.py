import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from workspace import batches, canonical_text, reconcile, stable_batches, validate_translation
from catalog import dialogue_context


class WorkspaceTests(unittest.TestCase):
    def test_reconcile_preserves_move_and_resets_changed_context(self):
        prior = [{"id": "a", "row": 0, "EN": "Text", "PTBR": "Texto", "context": {}},
                 {"id": "b", "row": 1, "EN": "Text", "PTBR": "Texto", "context": {}}]
        candidate = [{**prior[1], "row": 0, "PTBR": ""},
                     {**prior[0], "row": 1, "PTBR": "", "context": {"speaker": "unknown"}}]
        new, report = reconcile(prior, candidate)
        self.assertEqual([record["PTBR"] for record in new], ["Texto", ""])
        self.assertEqual([entry["change"] for entry in report], ["modified", "moved"])
        self.assertEqual(report[0]["old"]["PTBR"], "Texto")

    def test_batch_assignment_stable_across_deletions(self):
        previous = {"one": [{"id": "a"}, {"id": "b"}], "two": [{"id": "c"}, {"id": "d"}]}
        current = [{"id": identity} for identity in ("d", "e", "b", "c")]
        self.assertEqual([[row["id"] for row in batch] for batch in stable_batches(previous, current, 2)],
                         [["b"], ["c", "d"], ["e"]])

    def test_evidence_keeps_speaker_and_referent_distinct(self):
        info = dialogue_context(("import", "player"), "Kimi_mod.asc")
        self.assertEqual(info["speaker"]["name"], "Nancy Maple")
        self.assertEqual(info["speaker"]["gender"], "feminine")
        self.assertEqual(info["referent"]["certainty"], "unknown")
        self.assertEqual(info["addressee"]["certainty"], "unknown")
        unknown = dialogue_context(("import", "cUnknown"), "Kimi_mod.asc")
        self.assertEqual(unknown["script"], "Kimi_mod.asc")
        self.assertEqual(unknown["speaker"]["certainty"], "unknown")

    def test_context_evidence_roundtrips_without_gender_columns(self):
        evidence = {"source": "ScriptJessica#Speaker_Jessica",
                    "neighboring_label": "ScriptJessica#Speaker_Daniel"}
        row = {"id": "scene#unit", "row": 0, "EN": "He can wait.", "PTBR": "Fixture",
               "context": {"speaker": {"name": "Jessica", "certainty": "label", **evidence},
                           "addressee": {"certainty": "dynamic", "source": "player selection"},
                           "referent": {"name": "Daniel", "certainty": "explicit-pronoun",
                                        "gender": "masculine"}}}
        import json
        content = next(iter(batches([row], 500).values()))
        decoded = json.loads(content)
        updated, report = reconcile([decoded], [{**decoded, "row": 1, "PTBR": ""}])
        self.assertEqual(updated[0]["context"], row["context"])
        self.assertEqual(updated[0]["PTBR"], "Fixture")
        self.assertEqual(report[0]["change"], "moved")
        self.assertNotIn("gender", updated[0]["context"]["speaker"])
        self.assertEqual(updated[0]["context"]["addressee"]["certainty"], "dynamic")

    def test_missing_markup_is_rejected(self):
        with self.assertRaisesRegex(ValueError, "marcadores"):
            validate_translation({"id": "a", "EN": "<b>{value}</>", "PTBR": "{value}"})

    def test_starred_spoken_aside_is_text_but_keeps_its_wrapper_and_placeholders(self):
        row = {"id": "aside", "EN": "*<unless I find %d diamonds!>*"}
        validate_translation({**row, "PTBR": "*<a menos que eu encontre %d diamantes!>*"})
        for invalid in ("a menos que eu encontre %d diamantes!", "*<a menos que eu encontre diamantes!>*"):
            with self.subTest(invalid=invalid), self.assertRaisesRegex(ValueError, "marcadores"):
                validate_translation({**row, "PTBR": invalid})

    def test_batch_format(self):
        records = [{"EN": "first\nsecond"} for _ in range(501)]
        result = batches(records, 500)
        self.assertEqual([len(batch.splitlines()) for batch in result.values()], [500, 1])
        self.assertEqual(canonical_text(result["batch-0001.jsonl"].replace(b"\n", b"\r\n")),
                         result["batch-0001.jsonl"])


if __name__ == "__main__":
    unittest.main()
