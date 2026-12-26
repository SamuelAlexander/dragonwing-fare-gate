#!/usr/bin/env python3
"""Write scene specs for the Blender renderer: three gate lanes, pairs on one opening, 0.5 m apart, 9 pairs a scene.

    python3 scripts/make_specs.py          -> TEST scenes, 54 pairs: specs/pairs-b.yaml ... pairs-g.yaml (seeds 102 to 107), women's hair in four styles;
                                              long-b ... long-g, the same walks and clothes with every woman in the one long style
    python3 scripts/make_specs.py --tune   -> tuning scenes: pairs-a, cam-20, cam-40, cam-40f (facing the walkers), cam-90, mix-40 and mix-54, all one
                                              script (seed 101) under other cameras and hair, and tune-b, tune-c (pairs, seeds 111, 112), tune-n (normal traffic,
                                              seed 211) and their fresh twins tune-d, tune-e, tune-m (113, 114, 212), camera and hair as in the test
    python3 scripts/make_specs.py --normal -> normal traffic, TEST: specs/normal-a.yaml ... normal-e.yaml, 10 passes each, everyone has a ticket
                                              (3 with a suitcase, a queue of 4 at 0.8 m, 3 alone), hair in four styles; and child-a
                                              (seed 221): 9 adults, each with a 144 cm person 0.6 m behind and one ticket. Reported on its own line

    python3 scripts/make_specs.py --gap    -> gap-40, gap-30, gap-25: the same 9 walks (seed 231) with the follower 0.4, 0.3 and 0.25 m behind, head to head. At
                                              0.25 m an adult's chest touches the back in front. No mark: it shows where the count first fails

    python3 scripts/make_specs.py --packs  -> packs-a (seed 206): normal traffic again, 10 passes, everyone has a ticket and wears a backpack; 3 also pull a suitcase

    python3 scripts/make_specs.py --film   -> film: the video's scene, staged and not a test. Same camera, 2160 px at 24 frames a second, gates with flaps. The app gets it
                                              as 960 px at 12 a second, like the tests

Who taps: ids a (alone, or the first of a pair), s (suitcase) and q (queue). b is a follower without a ticket. scripts/taps.py reads that.

Camera, test scenes: "40", 3.2 m up and 1.9 m before the gate line, behind the walkers, 40 degrees down to a 1.6 m head at the line. "rec" is the
earlier 54 degree view (3.4 m up), kept for the tuning scenes made with it. People walk toward +y.
"""
import pathlib, random, sys
OUT = pathlib.Path(__file__).resolve().parents[1] / "specs"; LANES = (2.75, 4.0, 5.25); GATE = 6.0; START = 2.6; V = 1.1; FPS = 12
CAM = {"rec": ([4.0, 4.7, 3.4], [4.0, 6.0, 1.6], 18), "20": ([4.0, 2.2, 3.0], [4.0, 6.0, 1.3], 24), "90": ([4.0, 5.99, 4.6], [4.0, 6.0, 0.0], 24),
       "40": ([4.0, 4.1, 3.2], [4.0, 6.0, 1.6], 20), "40f": ([4.0, 7.9, 3.2], [4.0, 6.0, 1.6], 20)}      # f: facing the walkers


def mix(people, styles=("long01", "ponytail01", "bob01", "braid01")):
    """The renderer gives every woman the same long hair. Deal four styles in turn instead (or `styles`). The walks stay the same; clothes come out different, because the renderer draws them after the hair."""
    n = 0; out = []
    for p in people:
        if "sex: female" in p: p = p.replace("sex: female", "sex: female, hair: " + styles[n % len(styles)]); n += 1
        out.append(p)
    return out


def spec(name, seed, gap, cam="rec", hair=False, second=None, title=None):
    rnd = random.Random(seed); people = []; t = 0.0
    for r in range(3):
        for k, x in enumerate(LANES):
            i = r * 3 + k; t0 = round(0.2 + r * 2.9 + (0, 0.9, 1.7)[k] + rnd.uniform(-0.1, 0.1), 2); t = max(t, t0)
            body = lambda: "body: {sex: %s, stature_cm: %d}" % (rnd.choice(["male", "female"]), round(rnd.gauss(167, 8)))
            v = round(rnd.uniform(0.95, 1.3), 2)
            people += [f"  - {{id: a{i}, start: {{t: {t0}, at: [{x}, {START}]}}, steps: [{{walk: [{x}, 14.0], speed: {v}}}], {body()}}}",
                       f"  - {{id: b{i}, follow: {{who: a{i}, gap_m: {gap}}}, {second or body()}}}"]
    more = {"title": title} if title else {}
    write(name, seed, mix(people, ("long01",)) if hair == "long" else mix(people) if hair else people, round(t + (GATE + 2.2 - START + gap) / 0.95, 1), cam, **more)


def normal(name, seed, packs=False):
    rnd = random.Random(seed); lanes = list(LANES); rnd.shuffle(lanes); people, bags = [], []; ends = []
    body = lambda: "body: {sex: %s, stature_cm: %d}" % (rnd.choice(["male", "female"]), round(rnd.gauss(167, 8)))
    for k, x in enumerate(lanes[:2]):                       # one lane of suitcases, one of people alone
        for r in range(3):
            i = "as"[k] + str(r); t0 = round(0.2 + r * 2.9 + 0.7 * k + rnd.uniform(-0.1, 0.1), 2); v = round(rnd.uniform(0.95, 1.3), 2)
            px = round(x - 0.12 * k, 2); ends.append(t0 + (GATE + 2.2 - START) / v)
            people.append(f"  - {{id: {i}, start: {{t: {t0}, at: [{px}, {START}]}}, steps: [{{walk: [{px}, 14.0], speed: {v}}}], {body()}}}")
            if k: bags.append(f"  - {{id: bag{r}, type: suitcase, carried_by: {i}, hand: right, hold_m: 0.3, drop_t: DROP, set_down_s: 0.15, rgb: [{rnd.uniform(.05, .8):.2f}, {rnd.uniform(.05, .5):.2f}, {rnd.uniform(.05, .5):.2f}]}}")
    x = lanes[2]; people.append(f"  - {{id: q0, start: {{t: 1.0, at: [{x}, {START}]}}, steps: [{{walk: [{x}, 14.0], speed: 0.95}}], {body()}}}")
    people += [f"  - {{id: q{i}, follow: {{who: q0, gap_m: {0.8 * i:.1f}}}, {body()}}}" for i in range(1, 4)]
    if packs:
        c = random.Random(seed + 1000); bags += [f"  - {{id: pack{n}, type: backpack, carried_by: {i}, rgb: [{c.uniform(.03, .5):.2f}, {c.uniform(.03, .4):.2f}, {c.uniform(.03, .4):.2f}]}}" for n, i in enumerate(p.split("id: ")[1].split(",")[0] for p in people)]
    dur = round(max(ends + [1.0 + (GATE + 2.2 - START + 2.4) / 0.95]), 1)
    write(name, seed, mix(people), dur, "40", "\nobjects:\n" + "\n".join(bags).replace("DROP", str(round(dur - 0.3, 1))), "Fare gate, normal traffic, everyone has a ticket (synthetic)")


def film(name="film", seed=301):
    """One continuous moment: a pair in the middle gate, then a suitcase, a backpack and two paying passengers, then a second pair in the right gate."""
    v = 1.1; T = lambda y, t0, back=0.0: round(t0 + (y - START + back) / v, 2); L, M, R = LANES
    P = [("a0", M, 0.0, "male", None, 178), ("b0", "a0", 0.5, "male", None, 171), ("s0", R, 2.9, "male", None, 175), ("a1", L, 3.5, "female", "ponytail01", 166), ("q0", M, 4.0, "female", "bob01", 168),
         ("q1", "q0", 0.95, "male", None, 176), ("a3", L, 7.2, "male", None, 170), ("a2", R, 7.0, "male", None, 177), ("b2", "a2", 0.5, "female", "ponytail01", 167), ("a4", M, 7.9, "female", "braid01", 165)]
    lane = {}; people = []; opens = {L: [], M: [], R: []}
    for i, x, t, sex, hair, cm in P:
        body = f"body: {{sex: {sex}, {f'hair: {hair}, ' if hair else ''}stature_cm: {cm}}}"
        if isinstance(x, str): lane[i] = lane[x]; opens[lane[x][0]][-1][1] = T(6.75, lane[x][1], t); people.append(f"  - {{id: {i}, follow: {{who: {x}, gap_m: {t}}}, {body}}}")
        else: lane[i] = (x, t); opens[x].append([T(GATE - 0.7, t), T(6.75, t)]); people.append(f"  - {{id: {i}, start: {{t: {t}, at: [{x}, {START}]}}, steps: [{{walk: [{x}, 14.0], speed: {v}}}], {body}}}")
    write(name, seed, people, 13.0, "40", """
objects:
  - {id: bag0, type: suitcase, carried_by: s0, hand: right, hold_m: 0.3, drop_t: 12.7, set_down_s: 0.15, rgb: [0.75, 0.35, 0.12]}
  - {id: pack0, type: backpack, carried_by: a1, rgb: [0.05, 0.12, 0.3]}""", "Fare gate, the video's scene, staged (synthetic)")
    f = OUT / f"{name}.yaml"; s = f.read_text().replace("fps: 12", "fps: 24").replace("size: [960, 960]", "size: [2160, 2160]")
    for x in LANES: s = s.replace(f"at: [{x}, {GATE}], width: 0.9, length: 1.0}}", f"at: [{x}, {GATE}], width: 0.9, length: 1.0, flaps: {opens[x]}}}")
    f.write_text(s)


def write(name, seed, people, dur, cam, more="", title="Fare gate, two people on one opening (synthetic)"):
    pos, look, lens = CAM[cam]
    gates = "\n".join(f"    - {{type: gate, at: [{x}, {GATE}], width: 0.9, length: 1.0}}" for x in LANES)
    lines = "\n".join(f"  - {{name: lane{k + 1}, label: Lane {k + 1}, a: [{x - .45}, {GATE}], b: [{x + .45}, {GATE}], in_dir: {'down' if cam.endswith('f') else 'up'}, tailgate_s: 1.5}}" for k, x in enumerate(LANES))
    (OUT / f"{name}.yaml").write_text(f"""name: {name}
title: {title}
duration_s: {dur}
fps: {FPS}
size: [960, 960]
seed: {seed}
camera: {{pos: {pos}, look_at: {look}, lens_mm: {lens}}}
room:
  size: [8.0, 16.0]
  height: 5.0
  doors: [{{wall: n, at: 4.0, width: 5.0}}]
  props:
{gates}
lines:
{lines}
analytics: {{name: {name}, title: Fare gate (synthetic), camera: CAM 01, confidence: 30}}
people:
""" + "\n".join(people) + more + "\n")


if __name__ == "__main__":
    for i, c in enumerate("bcdefg"): spec(f"pairs-{c}", 102 + i, 0.5, "40", True); spec(f"long-{c}", 102 + i, 0.5, "40", "long")
    if "--tune" in sys.argv:
        for n, c, h in (("pairs-a", "rec", False), ("cam-20", "20", False), ("cam-90", "90", False), ("cam-40", "40", False), ("cam-40f", "40f", False), ("mix-40", "40", True), ("mix-54", "rec", True)): spec(n, 101, 0.5, c, h)
        spec("tune-b", 111, 0.5, "40", True); spec("tune-c", 112, 0.5, "40", True); normal("tune-n", 211)
        spec("tune-d", 113, 0.5, "40", True); spec("tune-e", 114, 0.5, "40", True); normal("tune-m", 212)       # fresh: opened once, after the counter was changed on b, c and n
    if "--normal" in sys.argv:
        for i, c in enumerate("abcde"): normal(f"normal-{c}", 201 + i)
        spec("child-a", 221, 0.6, "40", True, "body: {sex: female, race: asian, stature_cm: 144}", "Fare gate, an adult with a 144 cm person on one ticket (synthetic)")
    if "--packs" in sys.argv: normal("packs-a", 206, True)
    if "--film" in sys.argv: film()
    if "--gap" in sys.argv:
        for g in (0.4, 0.3, 0.25): spec(f"gap-{round(100 * g)}", 231, g, "40", True)
    print(sorted(p.name for p in OUT.glob("*.yaml")))
