"""A plain comparison of the words in two texts. No model, no search index."""

import re

_COMMON = frozenset(
    "a an the is are was be been it its of to in on for and or but not no so as at "
    "by with without from that this these those which what when where who how why "
    "can could may might must should will would do does did has have had you your i "
    "we they he she there their them then than also very just only one many most "
    "some any each every all both same other more less into over under about "
    "because while if else like such use used using get gets make makes made".split()
)
_ENDINGS = ("ing", "ers", "er", "ed", "es", "s", "ly")


def key_words(text: str) -> set[str]:
    """Return the meaningful words, shortened so that "caches" equals "caching"."""
    found = set()
    for word in re.findall(r"[a-z0-9]+", text.lower()):
        if word in _COMMON:
            continue
        for ending in _ENDINGS:
            if word.endswith(ending) and len(word) - len(ending) >= 3:
                word = word[: -len(ending)]
                break
        if len(word) > 3 and word[-1] == word[-2]:
            word = word[:-1]
        found.add(word[:6])
    return found


def shared_words(idea: str, text: str) -> float:
    """Return how much of the idea's wording is in the text, from 0 to 1."""
    wanted = key_words(idea)
    return len(wanted & key_words(text)) / max(len(wanted), 1)
