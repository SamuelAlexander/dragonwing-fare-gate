# Catch two people going through a fare gate on one ticket

A camera counts heads, the gate counts tickets, and the app speaks up when they don't match.

**Author:** Samuel Alexander  
**Hardware:** Qualcomm Dragonwing IQ-9075 EVK, Ubuntu 24.04  
**Software:** Qualcomm IMSDK 2.1 in Docker, Python, MQTT  
**Model:** YOLOX-S body, head and hand detector, 8-bit, no training  
**Difficulty:** Intermediate  
**Time:** About 1 hour, most of it the 1 GB container download  
**No board yet?** Step 1 replays my board run on any computer with Python 3  
**Repository:** https://github.com/SamuelAlexander/dragonwing-fare-gate

![A station gate seen from behind and above. A man taps and walks through lane 1, and its card turns green: 1 ticket, 1 person. A woman taps at lane 2 and a man walks through right behind her. The lane turns red: 1 ticket, 2 people. Then two people go through lane 1 close together, both have tapped, and the card turns green again: 2 tickets, 2 people](images/hero.gif)

*The app at work on the IQ-9075: the head boxes, the counts and the alert are its own output on this clip. The clip itself is AI-generated and shown at half speed, and the tickets are simulated. It shows how the app works; it isn't a test result.*

You have probably seen people slip through a fare gate, whether intentionally or by accident. The gate can't tell, because it counts tickets, not people.

## The problem

If someone steps in close behind a paying passenger, the gate opens and closes once and sees nothing wrong.

Counting people sounds easy, until two of them walk half a meter apart. From the front, the person behind disappears. So the question is: **can a camera still see two heads when two people try to look like one?**

On rendered test scenes the app caught 52 of 54 such pairs and raised 52 alerts. With every woman in long loose hair it caught 50 of 54, with 50 alerts. Of the 13 followers with long or bob hair it caught 11 (85 %). It raised no false alarm in 60 normal passes, but an adult with a child on one ticket usually does raise the alert (8 of 9 times with a 144 cm person), and staff judge.

Two things are still open: I haven't tested close pairs of real people from this camera position, and the app reads only recorded clips.

## How it works

![The pipeline in three panels. Left, a recorded clip of three gates and the ticket readers, which send a message over MQTT. Middle, the Dragonwing IQ-9075: decode on the video codec, resize on the GPU, find heads on the NPU, then counter.py follows each head over the line and gates.py matches heads to tickets. Right, gate staff get a red alert, 1 ticket, 2 people, and hourly counts per gate](images/how-it-works.png)

This is what the head model makes of the moment that matters, with two people about 0.6 m apart:

![The camera picture lifts into a row of layers: the picture, a dark map with a few bright cells where the model sees a head, and two cut-out heads with their scores, 0.91 and 0.90, both far above the 0.35 that is needed](images/two-heads.gif)

*The model's own scores from the board, for the AI-generated clip at the top, stopped just before the pair reaches the line. Their bodies overlap, but there are still two separate heads.*

Three choices do most of the work:

- **Count heads, not people.** When two people walk close together, a person detector tends to draw a box round both, and the feet of the second one are hidden. From behind and above, two heads usually stay apart.
- **Put the camera behind the walkers**, 3.2 m up and 40 degrees down. The second person's head is in view, and faces mostly aren't.
- **Compare with tickets, not with gate openings.** In a queue the gate stays open between two people who both paid. Counting openings would accuse the second one.

The app says "1 ticket, 2 people". It doesn't say who did wrong: it might be a parent with a child. Staff decide.

## Step 1: replay a run on your own computer

The counting and ticket logic is plain Python, with no packages to install. This feeds the heads my board found, and the ticket taps, through that logic:

```bash
git clone https://github.com/SamuelAlexander/dragonwing-fare-gate.git
cd dragonwing-fare-gate
S=samples/two-on-one-ticket
python3 -m app.replay --lanes $S/lanes.json --heads $S/heads.jsonl --taps $S/taps.jsonl --fps 12 --text
```

It starts like this:

```
   4.25 s  mismatch: 1 ticket, 2 people (lane1)
   5.31 s  pass: 1 ticket, 2 people (lane1)
   6.00 s  mismatch: 1 ticket, 2 people (lane2)
   6.59 s  pass: 1 ticket, 2 people (lane2)
   7.00 s  pass: 1 ticket, 1 person (lane3)
   ...
```

A `mismatch` is the alert, a `pass` the summary once the lane is quiet again. This is the run you just replayed:

![Three fare gates seen from behind and above. A pair walks through the middle gate and its panel turns red: 1 ticket, 2 people. In the right gate a woman with long hair follows a man and the panel stays at 1 person](images/catch-and-miss.gif)

*A rendered test scene with the app's own boxes and counts. Watch the right gate: that pair is a miss, the line at 7.00 s.*

Now change `S` to `samples/suitcases`. Ten people walk through, three of them pulling a suitcase and four in a tight queue. Nothing is flagged:

![Normal traffic at three gates. A man pulls a yellow suitcase through the middle gate and its panel reads 1 ticket, 1 person. In the left gate four people with four tickets follow each other closely](images/suitcases.gif)

*A suitcase has no head, so it doesn't count. The queue in the left gate is a single pass with four tickets and four people.*

## Step 2: set up the board

Flash and set up the board with [Qualcomm's guide](https://dragonwingdocs.qualcomm.com/Ubuntu/devices/iq9075-evk/set-up-the-device) if you haven't yet.

![The Dragonwing IQ-9075 evaluation kit, a blue box with a clear lid, switched on, on a wooden desk](images/board.jpg)

Then, on the board:

1. Install Docker and the MQTT broker first: the container picks up the MQTT library when it starts.

   ```bash
   sudo apt update && sudo apt install docker.io qcom-fastrpc1 mosquitto mosquitto-clients git curl
   ```

2. Add Qualcomm's device and environment files, which tell Docker how to reach the NPU, the GPU and the video codec:

   ```bash
   sudo mkdir -p /etc/cdi /etc/docker/env
   sudo curl -fL --retry 5 --retry-delay 10 -o /etc/cdi/qimsdk.json "https://git.codelinaro.org/clo/le/sdk-tools/-/raw/fcc71f5f12791f77d8174cb5772eab6c785578d7/qimsdk-debian/cdi/qcs9075_ubuntu_desktop_qimsdk.json?inline=false"
   sudo curl -fL --retry 5 --retry-delay 10 -o /etc/docker/env/qimsdk.env "https://git.codelinaro.org/clo/le/sdk-tools/-/raw/fcc71f5f12791f77d8174cb5772eab6c785578d7/qimsdk-debian/env/qcs9075_ubuntu_desktop_qimsdk.env?inline=false"
   ```

   > **Gotcha:** the server sometimes refuses with error 429, too many requests. Wait a minute and run that line again. `ls -l /etc/cdi/qimsdk.json /etc/docker/env/qimsdk.env` must show both files.

3. Get the container (1 GB to download, 4 GB on disk) and this repository:

   ```bash
   sudo docker pull artifacts.codelinaro.org/iot-solutions-microservices/qimsdk-python:2.1.0
   git clone https://github.com/SamuelAlexander/dragonwing-fare-gate.git
   cd dragonwing-fare-gate
   ./scripts/start_container.sh
   ```

You should see `started qimsdk-gate`.

Use 2.1.0: it's the image I tested with. The `latest` tag moved to 2.2.0 on 23 December 2026, and I haven't run this app on it.

## Step 3: run it on the NPU

```bash
./scripts/run_sample.sh two-on-one-ticket
```

You get the events from Step 1, now from the video. My board took 1.88 s for the 170 frames, first-frame setup included. Over the 8 s clip from the top looped 25 times (2,400 frames, 720 x 720) it managed 212 frames a second. That is reading from a file; the app itself needs 12.

![Three gates seen from behind. In the middle one two people passed on one ticket and the count is red. In the right one a woman with long hair follows a man and has no head box](results/test/catch-and-miss.jpg)

*What the app sees just after its second alert, in the middle gate. Right gate: the miss, because the woman behind has no head box.*

> **Gotcha:** IMSDK takes at most 8 output tensors from a model. This one had 9, and the pipeline died with `stack smashing detected`. The model in this repo has them joined into 6, with every value unchanged (`scripts/merge_outputs.py`).

> **Gotcha:** use the 8-bit model. The float version returned garbage on the NPU, with boxes all over the picture. A 16-bit overflow is the likely cause; I haven't proven it.

## Step 4: send the tickets live

With `--live` the clip plays at its real speed and the simulated taps arrive over MQTT, as a real reader would send them. The first `--live` run installs a small MQTT package in the container, so it needs the internet once. Listen in from a second terminal on the board:

```bash
mosquitto_sub -h 127.0.0.1 -t 'faregate/#' -v
```

```bash
./scripts/run_sample.sh staff-zone --live
```

This sample also has a staff-only area behind the right gate. Draw any polygon in `lanes.json`, at head height like the lines, and the app reports when someone is in it:

![A pair walks through the right gate into an area marked on the floor. The area turns red and a label reads: Someone in: Staff only](images/staff-zone.gif)

These are the messages:

| Topic | Direction | Example |
|---|---|---|
| `faregate/tap` | in | `{"lane": "lane1"}` for each accepted ticket |
| `faregate/event` | out | `{"event": "mismatch", "lane": "lane2", "text": "1 ticket, 2 people", ...}` |
| `faregate/counts` | out | tickets, people and passes for each lane and hour, sent once when the clip ends; hours count from its start |

No picture and no person leaves the board, only these messages.

## How it counts

`app/counter.py` follows each head from frame to frame and counts it once, when it moves from the entry side of a lane's line to the exit side. The line is drawn at head height, not on the floor.

The hard part is a head that vanishes. A taller person right behind can cover the head in front just as it reaches the line. So the counter remembers how fast the head was moving, and if that speed carries it over the line within 9 frames, it counts.

`app/gates.py` then compares each lane's heads with its tickets. It waits 0.4 s before raising an alert, because a ticket message can arrive late.

![On the left the pair walks over the line in lane 2. On the right the ticket sits at 2.25 s on a time line, then a head drops in at 2.92 s and another at 3.33 s. The totals read 1 ticket, 2 people, and at 3.75 s the alert comes](images/tickets-and-heads.gif)

*The app's own counts and times for the pair in the AI-generated clip at the top, slowed down. The second head is over the line at 3.33 s, no second ticket comes, and the alert follows at 3.75 s. Both heads get the same sign, because the app compares totals and can't know who paid.*

> **Gotcha:** the counter works in frames, not seconds. Its settings fit video at 12 frames a second. For a faster clip, drop frames to about that rate or change `lost` and `coast` in `app/counter.py`.

## Does it work?

I wrote down the pass marks and froze the settings before rendering the test scenes ([`results/pass-marks.md`](results/pass-marks.md)), then ran each test once. The 10 backpack passes came later: I set their mark before rendering them, but after the other 50 normal passes had scored 0 false alarms.

The clip at the top is a real run of the app on the IQ-9075, but it isn't a test and counts toward no number below: it is AI-generated, with five made-up people and simulated tickets. In the project's video it is also slowed down, and the station's screens are drawings. The app got every pass right. In a single frame the model took a handbag for a head, but the counter needs four sightings, so nothing was counted.

Three scenes are in `samples/` to replay. The other clips and the renderer aren't in this repository, so you can't repeat the whole test from it. All results are in [`results/test-results.md`](results/test-results.md), the logs in `results/test/`.

**Rendered people, through the app on the board**

| Test | Result | Alerts | Mark |
|---|---|---|---|
| Two people, 0.5 m apart, on the same ticket | **52 of 54 caught** | 52 | 49 |
| The same walks, every woman with long loose hair | 50 of 54 caught | 50 | none |
| 50 normal passes: suitcases, queues, people alone. No prams or wheelchairs yet | **0 false alarms in 50** | 0 | at most 1 |
| 10 more, everyone with a backpack | 0 false alarms in 10 | 0 | at most 1 in all 60 |
| An adult with a 144 cm person close behind, on the same ticket. This is a true count, not an evader, so staff judge | 8 of 9 raised the alert | 8 | none |

![Ten people with backpacks walk through three gates, some also with a suitcase. Every panel shows as many people as tickets](images/backpacks.gif)

*Everyone here wears a backpack and has a ticket. The heads stay visible above the bags, and no alert is raised.*

**Real people, filmed from straight above**

I also tried 100 recordings of volunteers in a crowd experiment, the only real footage I found with close pairs and exact positions. The camera looks straight down, which is not the view this app is built for. **It failed**, as I had predicted in writing: 300 of 989 close pairs were right (30 %, against a mark of 90 %), 37 % of all people were missed, and it counted 3.1 people per 100 who weren't there, against a mark of 2. A close pair here is two people in a row whose heads are 0.6 m apart or less as the second one crosses the line. These runs went through the head model and the counter only, not the whole app.

![Volunteers in green caps seen from straight above, squeezing through a gap. Red rings mark the heads the model did not find: eight in view, the ninth under the caption](results/real/overhead-miss.jpg)

*The worst frame of its run, not a typical one. The model probably learned heads from the side, not from the top.*

So don't mount the camera on the ceiling looking down. And until someone tests close pairs of real people from behind, treat the catch rate as a result for rendered people.

## Where it fails

**Closer than 0.4 m.** I sent the same nine pairs through at smaller gaps. At 0.4 m the app caught all 9, with 9 alerts. At 0.3 m it caught 6, with 6 alerts, and with the two people touching (0.25 m), 7, with 7 alerts.

![The same pair at three gaps, side by side. At 0.4 m the panel turns red: 1 ticket, 2 people. At 0.3 m and touching, only the taller person behind has a head box and the panel stays at 1 person](images/three-gaps.gif)

*The person behind is 19 cm taller and covers the head in front. At 0.4 m the app finds both heads in 6 frames in a row, enough to follow the first one through. At 0.3 m it manages 4 scattered frames, and touching only 2.*

**A child on an adult's ticket.** The app can't tell that this is allowed. With a 144 cm person behind an adult it raised the alert 8 of 9 times; I haven't tested smaller children. I tried to tell children from adults by head size, but the height estimate was off by 17 cm (standard deviation), far too rough.

**Someone who turns back while hidden.** The counter assumes a hidden head keeps going. If that person steps back out behind someone else, they are counted anyway. No test scene covers this.

**Long loose hair.** All six misses in the two rendered sets were followers with long hair. To check that it wasn't their clothes, I compared the same women in both sets: same body, same clothes, same walk. Some people in front changed hair too.

![The same woman in a white top walks through the middle gate twice. Left, with a ponytail, her head has a box and the panel turns red. Right, with long loose hair, there is no box and the panel stays at 1 person](images/same-woman-two-hairstyles.gif)

*Same woman, same moment. Left, a ponytail: caught. Right, long hair: missed.*

| The same 17 women | Caught | Head found in the last 12 frames before the line (median) |
|---|---|---|
| Bob, ponytail or braid | 17 of 17 | 12 |
| Long loose hair | 14 of 17 | 5 |

In the main test it caught every follower with short hair (30), a ponytail (7), a bob (6) or a braid (4), but only 5 of 7 with long loose hair. A system that misses some people more than others isn't fair, so test it by hairstyle and publish that too. All hair in my scenes is dark, so I can't say how long fair hair does.

**Other ways past a gate.** I haven't tested jumping over, crawling under or walking in the wrong way.

## Make it yours

- **Your footage:** the app reads H.264 MP4 files, not a live camera yet. Aim for 3.2 m up, 1.9 m before the gates, behind the walkers, with a field of view of about 84 degrees. Crop it square, as mine was (960 x 960): the app squeezes any other shape. Save it as `samples/NAME/clip.mp4`, with no spaces in the name. Add a `lanes.json` like the samples have: for each lane a `name`, a `line` at head height and `out`, a point on its exit side, in pixels of the 640 x 640 frame. Run it with `--reader` (next point), or add a `taps.jsonl` with the ticket times. If nothing prints, look in `runs/NAME/errors.log`.
- **Your gates:** publish a message to `faregate/tap` for each accepted ticket and run `./scripts/run_sample.sh NAME --reader`. That leaves out my simulated taps. The clip plays at its real speed, so tap in step with it. By default Mosquitto accepts only the board itself. For a reader on another device, put `listener 1883` and `allow_anonymous true` on two lines in `/etc/mosquitto/conf.d/gate.conf` and restart Mosquitto. Anyone on the network can then send a ticket, so do this only on a closed test network.
- **Before you trust it:** film staff walking through in pairs, with different hair, bags and gaps, and count the misses.

## Credits

- **Model:** YOLOX-S body, head and hand detector from the [PINTO model zoo](https://github.com/PINTO0309/PINTO_model_zoo), no. 426, Apache-2.0. Quantized with [Qualcomm AI Hub](https://aihub.qualcomm.com).
- **Hair labels** in `results/angle/hair-real.*`: made from the [P-DESTRE](https://arxiv.org/abs/2004.02782) drone videos, under their license, CC BY-NC-SA 4.0.
- **Overhead footage:** Geoerg et al., Forschungszentrum Jülich, [DOI 10.34735/ped.2022.3](https://doi.org/10.34735/ped.2022.3), CC BY 4.0. Everyone in it is a volunteer in an experiment, not a fare evader.
- **Rendered scenes:** made in Blender with MakeHuman characters. Nobody in them is real.
- **AI-generated clip:** a video model painted people and a station over my own plain Blender layout (`scripts/paint/gate_scene.py`; the scene tool it uses is not in this repository). Nobody in it is real either.
