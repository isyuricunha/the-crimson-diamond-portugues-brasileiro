"""Synthetic BSDIFF40 proof tests; game data is never required or included."""

import bz2
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from native_neutral_delta import verify_literal_edits


def word(n):
    return (abs(n) | ((1 << 63) if n < 0 else 0)).to_bytes(8, "little")


def assemble(control, diff, extra, target_size=12):
    return (b"BSDIFF40" + word(len(control)) + word(len(diff)) + word(target_size)
            + control + diff + extra)


def compress(steps, diff, extra, target_size=12):
    control = b"".join(word(n) for step in steps for n in step)
    return assemble(bz2.compress(control), bz2.compress(diff), bz2.compress(extra), target_size)


class NativeNeutralDeltaTests(unittest.TestCase):
    slots = [(3, 3, b"PT\0")]
    baseline = [(3, 3, 3), (6, 0, 0)]

    def verify(self, delta, edits=None, *, source_size=12, target_size=12):
        verify_literal_edits(delta, self.slots if edits is None else edits,
                             source_size=source_size, target_size=target_size)

    def test_complete_literal_and_negative_source_seek(self):
        self.verify(compress(self.baseline, bytes(9), b"PT\0"))
        self.verify(compress([(0, 0, -2), (5, 3, 3), (6, 0, 0)],
                             bytes(11), b"PT\0", 14),
                    [(3, 5, b"PT\0")], target_size=14)

    def test_unsorted_slots_and_multiple_slots_in_one_literal(self):
        self.verify(compress([(2, 5, 5), (5, 0, 0)], bytes(7), b"!P.T?"),
                    [(5, 5, b"T"), (2, 3, b"P")])

    def test_proof_rejects_changed_bytes_and_changed_padding(self):
        for extra in (b"XX\0", b"PTx"):
            with self.subTest(extra=extra), self.assertRaises(ValueError):
                self.verify(compress(self.baseline, bytes(9), extra))

    def test_protected_source_read_is_rejected_even_at_unrelated_target_offset(self):
        self.assertRaises(ValueError, self.verify,
                          compress([(3, 3, 0), (6, 0, 0)], bytes(9), b"PT\0"))
        self.assertRaises(ValueError, self.verify,
                          compress([(0, 0, 5), (1, 5, 0), (6, 0, 0)], bytes(7), b"__PT\0"))

    def test_target_must_fit_one_literal_not_diff_or_adjacent_operations(self):
        cases = [
            ([(3, 1, 3), (0, 2, 0), (6, 0, 0)], bytes(9), b"PT\0"),
            ([(3, 0, 3), (1, 2, 0), (6, 0, 0)], bytes(10), b"T\0"),
        ]
        for steps, diff, extra in cases:
            with self.subTest(steps=steps), self.assertRaises(ValueError):
                self.verify(compress(steps, diff, extra))

    def test_invalid_source_or_target_slot_inventory_is_rejected(self):
        delta = compress(self.baseline, bytes(9), b"PT\0")
        for slots in ([], [(3, 3, b"")], [(True, 3, b"k")], [(13, 3, b"x")],
                      [(3, 12, b"x")], [*self.slots, (5, 8, b"y")],
                      [*self.slots, (8, 5, b"y")]):
            with self.subTest(slots=slots), self.assertRaises(ValueError):
                self.verify(delta, slots)

    def test_bad_header_counts_seek_and_truncated_output(self):
        for delta in (b"bad", b"BSDIFF40" + word(-1) + word(2) + word(12) + bytes(32),
                      compress(self.baseline, bytes(9), b"PT\0", 13),
                      compress([(3, 3, 25), (6, 0, 0)], bytes(9), b"PT\0"),
                      compress([(-1, 3, 1)], b"", b"PT\0"),
                      compress([(3, -1, 1)], bytes(3), b""),
                      compress([(3, 3, 3), (5, 0, 0)], bytes(8), b"PT\0")):
            with self.subTest(length=len(delta)), self.assertRaises(ValueError):
                self.verify(delta)

    def test_rejects_dangling_streams_partial_controls_and_compressed_tails(self):
        raw = b"".join(word(n) for step in self.baseline for n in step)
        fields = [bz2.compress(raw), bz2.compress(bytes(9)), bz2.compress(b"PT\0")]
        for index in range(3):
            for tail in (b"x", bz2.compress(b""), bz2.compress(b"hidden")):
                pieces = fields.copy()
                pieces[index] += tail
                with self.subTest(index=index, tail_length=len(tail)), self.assertRaises(ValueError):
                    self.verify(assemble(*pieces))
            pieces = fields.copy()
            pieces[index] = pieces[index][:-3]
            with self.subTest(truncated=index), self.assertRaises(ValueError):
                self.verify(assemble(*pieces))
        for ctrl, diff, extra in ((raw + b"x", bytes(9), b"PT\0"),
                                  (raw, bytes(10), b"PT\0"), (raw, bytes(8), b"PT\0"),
                                  (raw, bytes(9), b"PT\0x"), (raw, bytes(9), b"PT")):
            with self.subTest(sizes=(len(ctrl), len(diff), len(extra))), self.assertRaises(ValueError):
                self.verify(assemble(*(bz2.compress(v) for v in (ctrl, diff, extra))))

    def test_streaming_paths_and_limit(self):
        big = 2 * 65536 + 71
        self.verify(compress([(0, big, big), (7, 0, 0)],
                             bytes(7), bytes(big - 3) + b"PT\0", big + 7),
                    [(big - 3, big - 3, b"PT\0")], source_size=big + 7, target_size=big + 7)
        with patch("native_neutral_delta._MAX_CONTROLS", 2), self.assertRaises(ValueError):
            self.verify(compress([(0, 0, 0), *self.baseline], bytes(9), b"PT\0"))


if __name__ == "__main__":
    unittest.main()
