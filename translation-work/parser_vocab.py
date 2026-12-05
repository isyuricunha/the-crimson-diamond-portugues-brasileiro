"""Edit the dictionary of the verified Windows 24742677 AGS data."""

from struct import pack, unpack_from

from crimson_ags import crypt

DICTIONARY = 35357


def read_words(data):
    size = unpack_from("<I", data, DICTIONARY)[0]
    offset = DICTIONARY + 4
    words = {}
    for _ in range(size):
        length = unpack_from("<I", data, offset)[0]
        offset += 4
        end = offset + length
        word = crypt(data[offset:end], -1).split(b"\0", 1)[0].decode("cp1252")
        group = unpack_from("<H", data, end)[0]
        words.setdefault(word.lower(), []).append(group)
        offset = end + 2
    if data[offset:offset + 4] != b"SCOM":
        raise ValueError("dicionário AGS não termina antes do script esperado")
    return words, offset, size


def aliases(profile):
    for target, options in profile["synonyms"].items():
        for option in options:
            yield option, target
    articles = ("a", "o", "as", "os", "um", "uma")
    for target, verbs in profile["verbs_with_articles"].items():
        for verb in verbs:
            yield verb, target
            for article in articles:
                yield f"{verb} {article}", target


def add_words(data, profile):
    words, end, count = read_words(data)
    added = {}
    for word, target in aliases(profile):
        # AGS resolves repeated dictionary words to the first entry.
        group = words[target][0]
        existing = words.get(word)
        if existing is not None:
            if existing != [group] and word != target:
                raise ValueError(f"o alias sobrescreveria um comando existente: {word}")
            continue
        if word in added and added[word] != group:
            raise ValueError(f"alias ambíguo: {word}")
        added[word] = group
    payload = bytearray()
    for word, group in added.items():
        entry = crypt(word.encode("cp1252") + b"\0", 1)
        payload.extend(pack("<I", len(entry)) + entry + pack("<H", group))
    result = (data[:DICTIONARY] + pack("<I", count + len(added))
              + data[DICTIONARY + 4:end] + payload + data[end:])
    verified, _, _ = read_words(result)
    if verified != (words | {word: [group] for word, group in added.items()}):
        raise ValueError("dicionário recompilado diverge das palavras esperadas")
    return result
