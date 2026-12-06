"""Verify that designated BSDIFF40 output slots are literal, source-independent edits."""

import bz2
from bisect import bisect_right
from collections.abc import Sequence


_CHUNK = 64 * 1024
_MAX_IMAGE = 512 * 1024 * 1024  # This profile's stock and target are both below 160 MiB.
_MAX_CONTROLS = 1_000_000
_MAX_SLOTS = 4096


def _number(data):
    word = int.from_bytes(data, "little")
    magnitude = word & ((1 << 63) - 1)
    return -magnitude if word >> 63 else magnitude


class _Block:
    """Bounded, single-stream bzip2 reader. Reject truncation, tails, and concatenation."""

    def __init__(self, data):
        self.data = data
        self.cursor = 0
        self.decoder = bz2.BZ2Decompressor()
        self.buffer = b""
        self.pos = 0

    def ready(self):
        while self.pos == len(self.buffer):
            if self.decoder.eof:
                if self.decoder.unused_data or self.cursor != len(self.data):
                    raise ValueError("unexpected trailing delta bytes")
                return False
            chunk = b""
            if self.decoder.needs_input:
                if self.cursor == len(self.data):
                    raise ValueError("truncated delta block")
                chunk = self.data[self.cursor:self.cursor + _CHUNK]
                self.cursor += len(chunk)
            try:
                self.buffer = self.decoder.decompress(chunk, max_length=_CHUNK)
            except (OSError, EOFError):
                raise ValueError("invalid compressed delta block") from None
            self.pos = 0
        return True

    def consume(self, size, *, expected=None, collect=False):
        got = 0
        result = bytearray() if collect else None
        while got < size:
            if not self.ready():
                raise ValueError("short delta block")
            n = min(size - got, len(self.buffer) - self.pos)
            if expected is not None or collect:
                part = memoryview(self.buffer)[self.pos:self.pos + n]
                if expected is not None and part != expected[got:got + n]:
                    raise ValueError("unexpected replacement literal")
                if collect:
                    result.extend(part)
            self.pos += n
            got += n
        return result


def verify_literal_edits(delta: bytes, edits: Sequence[tuple[int, int, bytes]], *,
                         source_size: int, target_size: int) -> None:
    """Verify output bytes and absence of reads from any corresponding source range.

    Each edit contains a stock offset, target offset, and complete same-length
    replacement including any padding. Neither the source nor the target game
    is needed. A canonical, single literal span must supply each target slot.
    """
    if (not isinstance(delta, bytes) or not 32 < len(delta) <= _MAX_IMAGE
            or delta[:8] != b"BSDIFF40"
            or any(type(n) is not int or not 0 < n <= _MAX_IMAGE
                   for n in (source_size, target_size))
            or _number(delta[24:32]) != target_size):
        raise ValueError("invalid delta header")
    control_n, diff_n = _number(delta[8:16]), _number(delta[16:24])
    if min(control_n, diff_n) <= 0 or 32 + control_n + diff_n >= len(delta):
        raise ValueError("invalid delta block extents")
    if not isinstance(edits, Sequence) or not 0 < len(edits) <= _MAX_SLOTS:
        raise ValueError("invalid native display slot inventory")
    sources = []
    targets = []
    for entry in edits:
        if not isinstance(entry, (tuple, list)) or len(entry) != 3:
            raise ValueError("invalid native display slot")
        src, dst, expected = entry
        if (type(src) is not int or type(dst) is not int or not isinstance(expected, bytes)
                or not expected or src < 0 or dst < 0 or src + len(expected) > source_size
                or dst + len(expected) > target_size):
            raise ValueError("invalid native display slot bounds")
        sources.append((src, src + len(expected)))
        targets.append((dst, dst + len(expected), expected))
    sources.sort()
    targets.sort(key=lambda row: row[0])
    for slots in (sources, targets):
        if any(left[1] > right[0] for left, right in zip(slots, slots[1:])):
            raise ValueError("overlapping native display slots")
    ends = [end for _, end in sources]
    view = memoryview(delta)
    a, b = 32 + control_n, 32 + control_n + diff_n
    controls, diff, extra = _Block(view[32:a]), _Block(view[a:b]), _Block(view[b:])

    old = written = steps = pending = 0
    while controls.ready():
        steps += 1
        if steps > _MAX_CONTROLS:
            raise ValueError("excessive delta control count")
        triple = controls.consume(24, collect=True)
        count, literal, seek = (_number(triple[i:i + 8]) for i in (0, 8, 16))
        if (count < 0 or literal < 0 or written + count + literal > target_size
                or abs(seek) > 2 * source_size):
            raise ValueError("invalid delta operation")
        # Match the launcher's handling of negative seeks and out-of-image
        # source bytes. The designated source slots are wholly inside the image.
        ix = bisect_right(ends, old)
        if count and ix < len(sources) and sources[ix][0] < old + count:
            raise ValueError("delta consumes a protected source slot")
        diff.consume(count)
        cursor = written + count
        end = cursor + literal
        while pending < len(targets) and targets[pending][0] < end:
            first, last, expected = targets[pending]
            if first < cursor or last > end:
                raise ValueError("target slot is not one complete literal")
            extra.consume(first - cursor)
            extra.consume(len(expected), expected=memoryview(expected))
            cursor = last
            pending += 1
        extra.consume(end - cursor)
        written = end
        old += count + seek
    if written != target_size or pending != len(targets) or diff.ready() or extra.ready():
        raise ValueError("delta length or coverage mismatch")
