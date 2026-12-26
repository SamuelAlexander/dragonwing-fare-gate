# Test results

Marks and settings: `results/pass-marks.md`, frozen before any of this was run. Every test is run once. Rendered and real results are never added together.

## Rendered people, through the app on the board (24 Dec 2026): G2a passes, G3b passes
18 scenes nobody had opened before, each run once through the app in IMSDK on the IQ-9075's NPU, every frame delivered. The people, the gates and the ticket taps are simulated.

| Test | Right | Alerts raised | Mark |
|---|---|---|---|
| **G2a**: two people, 0.5 m apart, on one ticket | **52 of 54 (96 %; exact 95 % range 87 to 99.5 %): pass** | 52 | 49 of 54 |
| G2a's twin: the same walks, every woman with long loose hair | 50 of 54 (93 %; 82 to 98 %) | 50 | no mark |
| **G3b**: 60 normal passes, everyone with a ticket: suitcases, backpacks, queues, people alone. No prams or wheelchairs. An adult with a child on one ticket usually raises the alert too (8 of 9, last row), and staff judge | 60 of 60 people counted, **0 false alarms (95 % range 0 to 6 %): pass** | 0 | at most 1 false alarm in all 60 |
| of these, the 10 with a backpack, 3 of them also with a suitcase (`packs-a`, added and run on 25 Dec 2026, after the other 50) | 10 of 10 people counted, 0 false alarms | 0 | expected 0 |
| An adult with a 144 cm person 0.6 m behind, on one ticket (`child-a`) | 8 of 9 counted as two | 8 | no mark. We predicted 9 alerts: **wrong** |

The headline, always in this form: **the app caught 52 of 54 rendered pairs on one ticket and raised 52 alerts; with every woman in long loose hair, 50 of 54 and 50 alerts. Of the 13 followers with long or bob
hair it caught 11 (85 %).**

![Three gates seen from behind. In the middle one, two people passed on one ticket and the count is red. In the right one, a woman with long hair follows a man and has no head box](test/catch-and-miss.jpg)

*Rendered scene pairs-d, frame 73 (6.08 s). Middle gate: a pair caught. Right gate: one of the two misses, a follower with long hair and no head box.*

| Follower's hair, G2a | Pairs | Caught | Alerts |
|---|---|---|---|
| Short (men) | 30 | 30 | 30 |
| Ponytail | 7 | 7 | 7 |
| Bob | 6 | 6 | 6 |
| Braid | 4 | 4 | 4 |
| **Long and loose** | 7 | **5** | 5 |
| Long and loose, in the twin | 24 | 20 | 20 |

### Is it the hair or the dark clothes?
Checked after the scoring, with no new run and no mark. **It is the long hair, not the clothes.** All 24 women walk in both sets with the same body, clothes and path, and 17 of them change only their hair
(some leaders' hair changes too).

| The same 17 women | Caught | Head found, of the last 12 frames before the line (median) |
|---|---|---|
| Bob, ponytail or braid | 17 of 17 | 12 |
| Long loose hair | 14 of 17 | 5 |

- **All 17 heads are found in fewer frames with long hair.** The missed followers in both sets were found in 0 or 1 of those 12 frames; the counter needs 4 sightings.
  One follower found in only 1 of the 12 was still caught, from frames outside that window.
- **Clothes don't explain the misses.** Of the six, four wear a dark top and two a light one (white, light grey). The 14 women with dark tops and other hairstyles were all caught.
  Among women with long hair, dark and light tops do about the same: 3 of 17 and 1 of 7 missed in the twin, too few to rule out a small effect.
- **What we can't tell apart: long hair and dark hair.** All hair in these scenes is dark (brightness 24 to 45 of 255), and long hair hangs over the back, so even a white top looks dark from behind. Long fair hair is untested.
- Commands: `scripts/hair_clothes.py`, then `scripts/hair_twins.py`. Logs: `results/test/hair-clothes.log`, `results/test/hair-twins.log`.

### Notes
- The groups are small, so the percentages by hair are rough. The twin shares all its walks with G2a: it is a second look, not 54 new passes, and the two are never added.
- **`child-a` was run later the same evening, once.** We had written "alerts every time" before the render; it alerted 8 times in 9. The miss is again a follower with long loose hair, a 144 cm person behind a 182 cm one.
  So the app neither spares an adult with a child nor flags them every time.
- The NPU cross-check outside IMSDK gives the same answer for every pass of these scenes: 52, 50, 0 (all 60) and 8.
- Backpack logs: `results/test/packs-a-*`. The settings, model and code were the frozen ones; the renderer change that added the backpacks left an old scene the same but for render noise.
- What it means: the method works on rendered people with this camera. No real footage of close pairs from this view has been tested.
- Commands: `scripts/app_scenes.sh SCENES`, `scripts/npu_scenes.sh SCENES`, then `scripts/score_app.py RENDERS DET heads_imsdk SCENES --csv ...`. Logs, one row a pass: `results/test/`.

## The gap where it fails (rendered, no mark): 0.3 m
Nine pairs, the same walks at each gap (seed 231), each scene run once through the app.

| Gap | Caught, app | Alerts | Missed | Cross-check outside IMSDK |
|---|---|---|---|---|
| 0.4 m | 9 of 9 | 9 | none | 8 of 9 |
| 0.3 m | **6 of 9** | 6 | 2 leaders, 1 follower | 6 of 9 |
| Touching, 0.25 m | **7 of 9** | 7 | 1 leader, 1 follower | 6 of 9 |

![The same pair at three gaps, side by side. At 0.4 m the panel turns red, 1 ticket, 2 people. At 0.3 m and touching, only the taller person behind has a head box and the panel stays at 1 person](../images/three-gaps.gif)

- **A new kind of miss: the leader disappears.** In both leader misses the person behind is taller, by 19 and 25 cm, and covers the head in front. The third miss is again a follower with long loose hair.
- We expected fewer right as the gap shrinks. From 0.4 to 0.3 m that holds. From 0.3 m to touching it doesn't, but one pair in nine is too small a difference to mean anything.
- For the pair in the picture, both heads were found together in 6 frames in a row at 0.4 m, in 4 scattered frames at 0.3 m and in 2 when touching (`results/test/gap-two-heads.log`).
- The two paths differ on the same pair twice, at 0.4 m and at 0.25 m. The cross-check gets frames shrunk to 640 x 640 and compressed again, so pairs that flip on that are at the edge.
- Nine pairs a gap show where it starts to fail, not a rate. Logs: `results/test/gap-*.log`.

## Real people, filmed from straight above (24 Dec 2026): both gates FAIL, as expected
All 100 runs of sessions 2PM, 3AM and 3PM (Juelich, DOI 10.34735/ped.2022.3, CC BY 4.0; volunteers in an experiment). 8-bit head model on the IQ-9075's NPU, default settings. The app does not use this view:
it films from behind at 40 degrees. These runs went through the head model and the lane counter only, not through IMSDK, and there are no tickets or alerts. A close pair is
two people in a row whose heads are 0.6 m apart or less when the second one crosses.

| Session | True crossings | Close pairs right (G2b, mark 90 %) | Extra people per 100 (G3a, mark 2) | People missed |
|---|---|---|---|---|
| 2PM, wheelchairs | 833 | 111 of 314 (35 %) | 2.5 | 275 (33 %) |
| 3AM, control | 714 | 76 of 271 (28 %) | 4.8 | 265 (37 %) |
| 3PM, suitcases | 905 | 113 of 404 (28 %) | 2.2 | 374 (41 %) |
| **Together** | **2452** | **300 of 989 (30 %): fail** | **3.1: fail** | **914 (37 %)** |

- Found heads sat 4 to 7 pixels from the true ones along the walking direction (median per session, a meter is 273; limit 15), so the counting line was not placed again (`results/real/line-check.log`).
- Commands: `scripts/real_runs.sh 2PM` (3AM, 3PM), then `scripts/score_real.py ~/Datasets/fare-gate/real/det heads_npu RUNS`. Logs: `results/real/*.log`, one row a run in `results/real/test-runs.csv`.
- What it means: a stock head model must not be used straight overhead. It says nothing about close pairs of real people from behind at 40 degrees; no such footage has been tested yet.

![Volunteers with colored caps seen from straight above, with rings on the heads the model did not find](real/overhead-miss.jpg)

*The worst frame of run 3PM050, not a typical one (`scripts/real_picture.py`).*

## The AI-generated clip (26 Dec 2026): a demo, not a test
Eight seconds, five made-up people, painted by a video model over a plain layout of ours (`scripts/paint/gate_scene.py`). It shows how the app works and counts toward no accuracy number. The app, its model and its settings are the frozen ones.
**The tickets are simulated.** A tap is sent when the hand is seen on the reader; those times were read by eye before the app ran on the clip.

| Pass | Tickets | People | Alert |
|---|---|---|---|
| Lane 1, a man alone | 1 | 1 | none |
| Lane 2, two people close together, on the same ticket | 1 | 2 | at 3.75 s, 0.42 s after the second head crossed |
| Lane 1, two people close together, both tapped | 2 | 2 | none |

- All 96 frames arrived, on the IQ-9075 through IMSDK (`results/paint/take1/scored.log`). A second run, live over MQTT, gave the same events (`live.log`, `mqtt.log`).
- Speed: the clip 25 times over, 2,400 frames in 11.32 s, first-frame setup included. That is 212 frames a second, read from a file (`speed.log`).
- **A wrong head:** in one frame, at 3.42 s, the model took the woman's handbag for a head, with a score of 0.83. The counter needs four sightings, so it wasn't counted.
- The film and the GIFs draw a box once the app has seen a head four times. The clip is slowed down, so pictures between frames are computed, boxes are averaged over three app frames, and a head missed for a single frame keeps its box. Counts, scores, times and alerts are never smoothed (`scripts/explainer/film.py`).
- The green card is the film's own sign: tickets and people match and 0.4 s went by since the last head. The app's own `pass` message comes later, once the lane is quiet, at 2.42 s and 7.00 s.
- The film shows the live run. There the tap of lane 2, made at 2.04 s, reached the app at 2.25 s. The scored run used the saved tap times.
- The first line of `mqtt.log` holds the counts of an earlier run, on three lanes. The broker keeps the last message and sends it to every new listener. The counts of this clip are the last line.
