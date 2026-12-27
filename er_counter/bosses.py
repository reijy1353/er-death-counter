"""Bundled boss list (base game + Shadow of the Erdtree) and fuzzy-ish search."""
from __future__ import annotations

import json
import re
from collections import Counter
from pathlib import Path

_BOSSES_FILE = Path(__file__).with_name("bosses.json")


def load_bosses() -> list[str]:
    names = json.loads(_BOSSES_FILE.read_text(encoding="utf-8"))
    return list(dict.fromkeys(names))  # dedupe, keep order


def fight_name(names: list[str | None]) -> str | None:
    """Everyone on the health bars: "A x2, B". None = the first name can't be read."""
    if not names or names[0] is None:
        return None
    counts = Counter(name for name in names if name)
    full = ", ".join(f"{name} x{n}" if n > 1 else name for name, n in counts.items())
    return full + " & others" if None in names else full


def short_name(names: list[str | None]) -> str | None:
    """The same, but short enough for the overlay: "A x2" or "A & others"."""
    return fight_name(names) if len(set(names)) <= 1 else names[0] and f"{names[0]} & others"


def _normalize(text: str) -> str:
    return " ".join(re.sub(r"[^a-z0-9]+", " ", text.lower()).split())


def search(query: str, bosses: list[str], limit: int = 15) -> list[str]:
    """Bosses containing every query word. Names starting with the query rank first,
    then names where a word starts with it, then earlier matches."""
    words = _normalize(query).split()
    if not words:
        return bosses[:limit]
    q = " ".join(words)
    scored = []
    for i, name in enumerate(bosses):
        norm = _normalize(name)
        if not all(w in norm for w in words):
            continue
        if norm.startswith(q):
            rank = 0
        elif f" {words[0]}" in f" {norm}":
            rank = 1
        else:
            rank = 2
        scored.append((rank, norm.find(words[0]), i, name))
    scored.sort()
    return [name for *_, name in scored[:limit]]
