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
    # A compound command may need a dedicated group when natural PT-BR
    # reverses the original word order. Register the original phrase too,
    # so the existing Said() pattern resolves to exactly the same group.
    for phrase in profile.get("compound_commands", []):
        group = phrase["group"]
        variants = [phrase["original"], *phrase["aliases"]]
        if type(group) is not int or not 1 <= group < 29999:
            raise ValueError("invalid compound command group")
        occupied = {word for word, groups in words.items() if group in groups}
        if occupied - set(variants) or group in added.values():
            raise ValueError("compound command group already occupied")
        if len(set(variants)) != len(variants) or len(variants) < 2:
            raise ValueError("invalid compound command variants")
        for word in variants:
            if len(word.split()) < 2 or word != word.lower():
                raise ValueError("compound command must be a lowercase phrase")
            if word in words and words[word] != [group]:
                raise ValueError(f"compound command collides with {word}")
            if word in added:
                raise ValueError(f"compound command collides with alias {word}")
            if word not in words:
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
