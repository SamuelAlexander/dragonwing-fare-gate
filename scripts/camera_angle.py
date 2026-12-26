#!/usr/bin/env python3
"""How steep must the camera be to see the head of someone hidden behind another person?

Pure geometry (a calculation, not a measurement): side view, camera at height H, both people walk toward and
under it. The leader blocks everything below the sight line that grazes the top of the
leader's head. The follower counts as visible while the top `head` metres clear that line.
Writes results/camera/angle.csv (angle needed) and results/camera/pass.csv (for how much
of a walk through the gate the follower's head is in view and separate).
"""
import csv, math, pathlib

OUT = pathlib.Path(__file__).resolve().parents[1] / "results" / "camera"
HEAD = 0.20          # m of the follower's head that must show (crown to about the mouth)
BACK = 0.10          # m from the leader's body axis to the back of the head, which grazes
SPEED = 1.1          # m/s
PAIRS = [("same height", 1.70, 1.70), ("5 cm shorter", 1.70, 1.65),
         ("15 cm shorter", 1.75, 1.60), ("35 cm shorter", 1.85, 1.50)]


def shown(H, d, h1, h2, gap):
    """Metres of the follower's head above the leader's sight line. d: camera to leader, m."""
    d1, d2 = d + BACK, d + gap
    slope = (H - h1) / d1
    return h2 - (H - slope * d2)


def angle_needed(h1, h2, gap):
    """Smallest angle below horizontal at which HEAD metres of the follower show."""
    drop = h1 - h2 + HEAD
    return math.degrees(math.atan2(drop, gap - BACK))


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    with open(OUT / "angle.csv", "w", newline="") as f:
        w = csv.writer(f); w.writerow(["pair", "leader_m", "follower_m", "gap_m", "angle_deg"])
        for name, h1, h2 in PAIRS:
            for gap in (0.3, 0.4, 0.5, 0.75, 1.0):
                w.writerow([name, h1, h2, gap, round(angle_needed(h1, h2, gap), 1)])
    with open(OUT / "pass.csv", "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["camera_h_m", "pair", "gap_m", "visible_from_d_m", "seconds_visible_before_under"])
        for H in (2.6, 3.0, 3.5, 4.0):
            for name, h1, h2 in PAIRS:
                for gap in (0.3, 0.5):
                    ds = [i / 100 for i in range(0, 601) if shown(H, i / 100, h1, h2, gap) >= HEAD]
                    far = max(ds) if ds else None
                    w.writerow([H, name, gap, far, None if far is None else round(far / SPEED, 2)])
    print((OUT / "angle.csv").read_text()); print((OUT / "pass.csv").read_text())


if __name__ == "__main__":
    main()
