import re

# Legal-entity suffixes which may follow a comma inside a single name,
# e.g. the comma in "CAPCOM CO., LTD." is part of the name, not a separator.
# The trailing (?![A-Za-z]) prevents matching a suffix in the middle of a word,
# e.g. "Inc" inside "Incredible" or "CO" inside "Cool".
_LEGAL_SUFFIX_PATTERN = (
    r'(?:INC|LLC|LTD|L\.T\.D\.|CO|CORP|CORPORATION|PLC|BV|B\.V\.|NV|SA|S\.A\.|'
    r'S\.L\.|S\.R\.L\.|S\.R\.O\.|A\.S\.|GMBH|AG|OY|AB|SE|KK|PTY|PTE)(?![A-Za-z])'
)

# A comma acts as a separator only when the next word is NOT a legal-entity suffix.
# NB: the whitespace and the suffix check are inside a single lookahead, so that
# the regex engine cannot backtrack to a shorter whitespace match and wrongly split.
_SEPARATOR = re.compile(
    r',(?=\s*(?!' + _LEGAL_SUFFIX_PATTERN + r')\S)\s*',
    re.IGNORECASE,
)

_DANGLING_SUFFIX = re.compile(r'^' + _LEGAL_SUFFIX_PATTERN + r'\.?$', re.IGNORECASE)


def split_comma_separated_string(text: str) -> list[str]:
    # SteamSpy provides the list of developers and publishers as a single string,
    # in which commas are usually separators, except inside names such as "CAPCOM CO., LTD.".
    return [item.strip(' ,') for item in _SEPARATOR.split(text) if item.strip(' ,')]


def is_dangling_suffix(name: str) -> bool:
    # Detect leftover fragments such as "LTD.", which indicate that a name was wrongly split.
    return _DANGLING_SUFFIX.match(name) is not None


def main() -> bool:
    # noinspection SpellCheckingInspection
    input_text = 'Valve, CAPCOM CO., LTD., Hidden Path Entertainment'

    print(split_comma_separated_string(input_text))

    return True


if __name__ == '__main__':
    main()
