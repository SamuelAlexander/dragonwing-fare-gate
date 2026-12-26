# Pass marks and frozen settings

**Status: FROZEN, 24 Dec 2026, on the code of commit 53f87fc.** Committed on 24 Dec 2026 at 17:34, before the first test scene was rendered; the first score was committed at 21:23. (Times are UTC+7. The public repository starts as a single commit, so a reader has to take this order, and the commit numbers on this page, on my word.) Nothing below changes until the test has been
scored and published; the counter and the ticket rules do not change after it either.

How the freeze was reached: fresh tuning scene tune-b scored 7 of 9, under the agreed line of 8, so the counter was changed. The line for the freeze was then set before tune-d, tune-e and tune-m were opened,
each once: 17 of 18 pairs or better, neither scene under 8, no false alarm on tune-m. Result: **18 of 18 pairs, and 10 of 10 people with 0 false alarms on tune-m** (`results/imsdk/tune-de-heads_imsdk.log`,
`results/imsdk/tune-m-heads_imsdk.log`). The old counter also scores 18 of 18 on d and e, so they show that the change does no harm, not that it helps.

## Marks
A pass is one ticket holder and whoever follows without a ticket. "Right" means both people were counted and nobody extra (`scripts/score_app.py`).

| Test | What | Mark |
|---|---|---|
| G2a, rendered people | 54 passes of two people 0.5 m apart on one ticket: `pairs-b` to `pairs-g`. All 54 count, one run | 49 of 54 right (90 %). 48 or fewer is a fail |
| G2a twin, rendered people | The same 54 walks and clothes with every woman in the one long hairstyle: `long-b` to `long-g`, same settings | No mark. Always published in the same table and sentence as G2a |
| G2b, real people, filmed from straight above | Juelich volunteers in the 0.9 m gap, every pair whose heads cross 0.6 m apart or less, runs 2PM, 3AM, 3PM | 90 % of pairs counted as two |
| G3a, real people, filmed from straight above | 300 or more single crossings, suitcases and wheelchairs among them, the same runs | At most 2 extra people per 100. Always published with the share of people missed |
| G3b, rendered people | 50 normal passes, everyone with a ticket: `normal-a` to `normal-e` (15 with a suitcase, 5 queues of 4 at 0.8 m, 15 alone) | At most 1 false alarm ("mismatch" event) in 50 |
| G3b, backpacks | 10 normal passes, everyone with a ticket and a backpack, 3 of them also with a suitcase: `packs-a`, seed 206. Added 24 Dec 2026 after G3b's 50 were scored (0 false alarms) and before this scene was rendered; settings unchanged. Opened once | At most 1 false alarm in all 60 normal passes together. The 10 are also published on their own line. Expected: 0 |
| An adult with a 144 cm person, rendered | 9 adults, each with a 144 cm person 0.6 m behind, on one ticket: `child-a` | No mark, own line. Expected, written before the render: **alerts every time** |
| The gap where it fails, rendered | The same 9 pairs at 0.4 m, 0.3 m and 0.25 m (touching): `gap-40`, `gap-30`, `gap-25`, seed 231. Added after the freeze, before they were rendered; settings unchanged | No mark. Expected: fewer right as the gap shrinks. The first miss goes into the video |

- Results are also published by the follower's hairstyle, with counts: 30 men with short hair, 7 long, 6 bob, 7 ponytail, 4 braid. If the 13 followers with long or
  bob hair are caught under 90 % of the time, that is said next to the headline.
- **G3b does not cover an adult with a child.** Version 1 has no child rule: height from the head box is off by 17 cm (standard deviation, 34 rendered walks, `results/angle/height.log`), too rough to
  tell a child from an adult. Wherever G3b's result is published, the same sentence or table says that an adult with a child on one ticket raises the alert, and that staff judge. The renderer's shortest
  body is about 144 cm, so `child-a` is "an adult with a 144 cm person", not a small child.
- G3b is **partial** until the backpack passes from the brief have a scene. (They have one since 25 Dec 2026: `packs-a`, run once. The marks did not change.)
- The number of alerts the app raised is printed beside every count of pairs, because a pair can be counted right and still miss its alert.
- Rendered and real results are never added together.

## What we expect, written before the test
- **G2b: we expect a fail.** 21 of 52 close pairs were right on the tuning runs (14 of 52 with the counter before 24 Dec, 17:00). It films straight down, a view we ruled out, and it does not
  decide the camera. The mark stays because it was written together with the camera choice of that time. No tuning or training for that view. The three runs are opened once, for G2b and G3a
  together, after the freeze.
- **G3a: we now expect a fail too.** The same view and runs. On the tuning runs the new counter finds more people (46 of 150 missed, 62 before) and also counts more who are not there: 3.3 extra per 100,
  1.3 before, against a mark of 2. The old counter passed only because it missed so many. Log: `results/caps/counter-old-new.log`. We did not tune on it.
- **G2a: the tuning score is no estimate.** 9 of 9 pairs in one scene chose the camera (exact 95 % range 66 to 100 %). Three of those followers counted on 4 or 5 sightings; the counter now needs 4, so
  those pairs have one sighting to spare or none. On fresh scene tune-b the app then scored 7 of 9, and the counter was changed.
- **Known risk, no scene covers it:** someone who turns back while hidden is counted as gone through. The README says so.
- **One tuning pair sits on the edge.** The app scores 9 of 9 on scene mix-40 from the original clip and 8 of 9 from the same clip shrunk to 640 x 640 first. We score original clips because that is
  what a user feeds the app; this was written before any test render. (With the counter of that time.)
- **The counter works in frames, not seconds.** 9 frames hidden is 0.75 s in the rendered clips (12 a second) and 0.6 s in the Juelich film (15 a second). A live camera at 30 a second needs new values.

## How the real runs are scored (added 24 Dec 2026 after the freeze, before any of them was opened; no mark or setting changes)
- **All runs of sessions 2PM (wheelchairs), 3AM (control) and 3PM (suitcases) that the archive holds: 100 runs.** None is left out, so none can be picked.
- Prepared and scored like the tuning runs: `scripts/juelich_prep.py`, `scripts/detect.py --npu` (the 8-bit model on the NPU), `scripts/score_real.py` with the default settings. They do not go through the IMSDK app.
- The counting line was placed with the tuning sessions. The camera may have been moved between days, so the line's place is checked first against the true head positions, per session. If the median offset (`scripts/line_check.py`; the
  tuning sessions: 3, 3 and 8 pixels, a meter is 273) is over 15 pixels, that session's line is placed again with `scripts/juelich_fit.py`, and both scores are published. Nothing else is adjusted.
- Results are printed per session and together. The marks are judged on all 100 runs together.

## Why the hairstyles changed
The renderer gives every woman one long hairstyle, picked for how it looks from the front. On tuning scene a, at 40 degrees, that style scored 6 of 9 pairs on the Mac and
7 of 9 on the NPU; with four styles dealt in turn (long, ponytail, bob, braid) it scored 9 of 9 on both. We changed after seeing the single style fail on tuning scenes and before any
test scene was rendered. In the renders at 40 degrees, long loose hair is seen in 55 to 60 % of frames, against 91 % for 10 real people in an easier test (P-DESTRE drone videos, `hair-real.log` in `results/angle/`). That is why the
single-style twin is rendered and published too.

## Frozen
| Item | Value |
|---|---|
| Camera | 3.2 m up, 1.9 m before the gate line, behind the walkers, 40 degrees down to a 1.6 m head at the line, 20 mm lens |
| Hair | `mix()` in `scripts/make_specs.py`, the rule of commit 051662d: long, ponytail, bob, braid in turn |
| Seeds | pairs-b to -g and long-b to -g: 102 to 107. normal-a to -e: 201 to 205. child-a: 221 |
| Scored run | The app itself: `scripts/gate_app.py` in IMSDK on the board, on the original 960 x 960 clip at 12 frames a second. Every frame must arrive, or the run is void and repeated. `scripts/detect.py --npu` on the same scenes is a cross-check, printed beside it and not scored. Before the freeze, and before tune-m was opened, one fault in the app's clock was fixed: it started 0.17 s late on these clips, so saved taps came two frames early (`results/imsdk/clock-fix.log`). The scorer counts time from frame numbers and was never affected |
| Model | YOLOX-S head detector, 8-bit, on the NPU: `models/heads_w8a8_6out.tflite` (md5 7dc4200443998d40ef29aa138fba19e9), the same weights as `heads_w8a8.tflite` (md5 8c5e7e00ccdb7effaef6e0371ffc08ef) with its outputs joined from 9 to 6 |
| One body, one head (`app/fuse.py`) | Off |
| Counter (`app/counter.py`) | enter 0.35, keep 0.15, reach 0.9, lost 6, min_hits 4, dead 0.35, coast 9 |
| Ticket rules (`app/gates.py`) | defaults: late 0.4 s, clear 1.5 s, split 0.6 s, valid 10 s, child rule off. A hidden head counted late goes to the pass in which it crossed |

**26 Dec 2026, about the video.** The gap row above says the first miss goes into the video. The first cut showed it. The published video is now the demo only: no miss, and no score either, so none of the results above is quoted there without its
companion. Every miss and every result stay in the README, beside the headline as written above.
