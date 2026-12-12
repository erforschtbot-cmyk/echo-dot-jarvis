#!/usr/bin/env python3
"""Nachschlagewerk fuer den Sprach-Agenten: Geraet suchen, Ziel sehen.

Zweck: Wenn die exakte Erkennung nicht greift (STT-Verhoerer, Beugung,
Zusammenschreibung), soll die KI **gezielt nachschlagen** koennen statt zu
raten oder den langsamen Alexa-Weg zu nehmen.

Rein lesend. Schreibt nichts, schaltet nichts.
"""
from __future__ import annotations

import difflib
import json
import unicodedata

def _norm(text: str) -> str:
    s = unicodedata.normalize("NFKD", str(text)).casefold()
    return "".join(c for c in s if not unicodedata.combining(c))


def _managed_entries():
    import deviceindex
    index = deviceindex.load() if deviceindex.PATH == deviceindex.FIXED else None
    if not index:
        return None
    return [dict(name=d['name'], source='local', room=d.get('room'),
                 writable=sorted(d['caps']), targets=d['caps'], broken=d['broken'])
            for d in index['by_name'].values()]


def _score(term: str, name: str) -> tuple[float, str]:
    """(Guete 0..100, Grund). Nur exakte und nachvollziehbare Treffer."""
    t, n = _norm(term).strip(), _norm(name).strip()
    if not t or not n:
        return 0.0, ""
    if t == n:
        return 100.0, "exakt"
    if ''.join(c for c in t if c.isalnum()) == ''.join(c for c in n if c.isalnum()):
        return 99.0, "getrennt"
    # Einzelwort im Namen enthalten ("leselampe" -> "Leselampe")
    if t in n.split() or n in t.split():
        return 92.0, "wort"
    if len(t) >= 4 and t in n:
        return 88.0, "teil"
    # STT-Verhoerer ("leselampeh" -> "leselampe"): Anfang muss stimmen.
    for size in range(min(len(n), len(t)), 3, -1):
        if t.startswith(n[:size]) or n.startswith(t[:size]):
            share = size / max(len(n), len(t))
            if share >= 0.6:
                return 70.0 + 20.0 * share, "anfang"
    ratio = difflib.SequenceMatcher(None, n, t).ratio()
    if ratio >= 0.75:
        return 60.0 + 20.0 * ratio, "aehnlich"
    return 0.0, ""


def search(term: str, limit: int = 8) -> dict:
    """Geraete suchen. Liefert Kandidaten mit ihren schaltbaren Zielen."""
    entries = _managed_entries()
    if entries is None:
        return dict(ok=False, reason='geraeteverwaltung-nicht-verfuegbar', candidates=[], found=0)
    scored = []
    for entry in entries:
        score, why = _score(term, entry["name"])
        if score > 0:
            scored.append((score, why, entry))
    if not scored:
        return {"ok": True, "query": term, "found": 0, "candidates": [],
                "hint": "Kein Geraet passt. Andere Schreibweise versuchen."}
    scored.sort(key=lambda item: (-item[0], len(item[2]["name"])))
    top = scored[0][0]
    candidates = []
    for score, why, entry in scored[:limit]:
        # Nur echte Treffer zeigen, keine schwache Streuung.
        if score < max(60.0, top - 25.0):
            continue
        item = {
            "name": entry["name"],
            "source": entry["source"], "room": entry.get("room"),
            "writable": entry["writable"],
            "targets": entry["targets"],
            "match": why,
            "score": round(score, 1),
        }
        if entry.get("manufacturer"):
            item["manufacturer"] = entry["manufacturer"]
        if entry.get("description"):
            item["description"] = entry["description"]
        if entry.get("broken"):
            item["broken"] = entry["broken"]
        candidates.append(item)
    return {
        "ok": True,
        "query": term,
        "found": len(candidates),
        "candidates": candidates,
        "hint": (
            "Zum Schalten den Geraetenamen exakt verwenden, "
            "z. B. 'Leselampe aus'. Kein Raten bei mehreren Treffern."
        ),
    }


def main(argv: list[str]) -> int:
    term = " ".join(argv).strip()
    if not term:
        print(json.dumps({"ok": False, "reason": "kein-suchbegriff"}))
        return 2
    print(json.dumps(search(term), ensure_ascii=False))
    return 0


if __name__ == "__main__":
    import sys
    sys.exit(main(sys.argv[1:]))
