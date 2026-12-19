"""Orthographische Normalisierung dialektaler Lemmata.

Dialektwörterbücher verschriften dieselbe Lautung sehr unterschiedlich
(Huus / Hius, Peerd / Piärd, Foot / Faut). Für den Vergleich wird jede
Schreibung auf einen groben, regelbasierten Normalisierungsschlüssel
abgebildet. Die Regeln sind bewusst transparent gehalten, damit sie von
Dialektolog*innen geprüft und erweitert werden können.
"""
from __future__ import annotations

import re
import unicodedata

# (Beschreibung, Muster, Ersetzung) - Reihenfolge ist relevant.
RULES: list[tuple[str, str, str]] = [
    ("Brechungsdiphthong iä -> e (Piärd, Miälk)", r"iä", "e"),
    ("Umlaut ä -> e", r"ä", "e"),
    ("Umlaut ö -> o", r"ö", "o"),
    ("Umlaut ü -> u", r"ü", "u"),
    ("Diphthong iu -> u (Hius)", r"iu", "u"),
    ("Diphthong ao / oa -> a (Maond, Woater)", r"ao|oa", "a"),
    ("Diphthong au -> o (Faut, graut, Kau)", r"au", "o"),
    ("Diphthong ei -> e (Snei)", r"ei", "e"),
    ("Langvokal ie -> i (Swien, Kiese)", r"ie", "i"),
    ("sch -> sk (Fisch / Fisk)", r"sch", "sk"),
    ("ck -> k", r"ck", "k"),
    ("Dehnungs-h nach Vokal tilgen (Koh)", r"(?<=[aeiou])h(?=[^aeiou]|$)", ""),
    ("Doppelbuchstaben vereinfachen (Huus, Kopp)", r"(.)\1+", r"\1"),
    ("Auslautendes -e tilgen (Katte, Sunne)", r"(?<=..[^aeiou])e$", ""),
]
_COMPILED = [(d, re.compile(p), r) for d, p, r in RULES]


def normalize(form: str, trace: bool = False):
    """Normalisierungsschlüssel für eine Schreibform berechnen.

    >>> normalize("Piärd"), normalize("Peerd")
    ('perd', 'perd')
    """
    s = unicodedata.normalize("NFC", form).lower().strip()
    steps = []
    for desc, rx, repl in _COMPILED:
        new = rx.sub(repl, s)
        if new != s:
            steps.append((desc, s, new))
            s = new
    return (s, steps) if trace else s
