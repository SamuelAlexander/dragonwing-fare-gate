#!/usr/bin/env python3
"""The simulated ticket taps of a rendered scene, from its spec: who taps, in which lane, when. Simulated, and labeled so.

    uv run --with pyyaml scripts/taps.py specs/pairs-a.yaml     -> one JSON line a tap: {"t", "lane", "who"}

A person whose id starts with a, s or q taps when 0.7 m before the gate line, where the reader sits. A follower (b) never does.
"""
import json, sys
READER = 0.7


def taps(spec):
    P = {p["id"]: p for p in spec["people"]}; out = []
    for i, p in P.items():
        if i[0] not in "asq": continue
        lead, gap = (P[p["follow"]["who"]], p["follow"]["gap_m"]) if "follow" in p else (p, 0.0)
        (x, y), w = lead["start"]["at"], lead["steps"][0]
        ln = min(spec["lines"], key=lambda l: abs((l["a"][0] + l["b"][0]) / 2 - x))
        out.append({"t": round(lead["start"]["t"] + (ln["a"][1] - READER - y + gap) / w["speed"], 3), "lane": ln["name"], "who": i})
    return sorted(out, key=lambda r: r["t"])


if __name__ == "__main__":
    import yaml
    for r in taps(yaml.safe_load(open(sys.argv[1]))): print(json.dumps(r))
