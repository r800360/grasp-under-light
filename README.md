# Grasp Under Light

**Can the same gripper miss the same handle when only the light changes?**

[Explore the 128 matched tests](https://r800360.github.io/grasp-under-light/) · [Watch the 70-second demo](https://r800360.github.io/grasp-under-light/grasp-under-light.mp4) · [Read all 512 rollout results](docs/trials.csv)

![A parallel-jaw gripper pulling the drawer during C# playback in Lucky Engine](docs/bench.png)

A small, controlled perception experiment by Rohan Sachdeva. I used OpenAI Codex to help implement the scene, run the experiments, and produce the demo and site. This is an independent simulation project.

## What changed

The training sets shared the same 160 handle positions, camera, geometry, and image count. One used fixed light. The other randomized the key light's position, color, and intensity. Both PyTorch ensembles saw the same 32 held-out handle positions under four test lights. All four methods used the same controller.

| Test light | Fixed training | Varied training | Color rule | True position |
|---|---:|---:|---:|---:|
| Studio | 32/32 | 32/32 | 32/32 | 32/32 |
| Side light | 15/32 | 28/32 | 22/32 | 32/32 |
| Cool light | 32/32 | 32/32 | 32/32 | 32/32 |
| Glare | 12/32 | 22/32 | 1/32 | 32/32 |
| **Passes** | **91/128** | **114/128** | **87/128** | **128/128** |
| Mean absolute horizontal error | 26.53 mm | 3.75 mm | 15.35 mm | 0 mm |

Varied training recovered **23** misses, retained all 91 earlier successes and still failed on 14 frames. On the familiar studio light, fixed training actually had the lower mean error (0.30 vs 0.47 mm). The overall error gap is sensitive to large misses. On 17 side-lit inputs the fixed model predicted almost the same right-side coordinate near +113 mm.

**Why contact matters.** The drawer must travel at least 80 mm. Both gripper pads must also touch the pull for a total of at least 640 ms during the 800 ms pull phase. Eleven of the varied model's 14 misses cleared the distance threshold. Counting travel alone would have reported 125/128. The rule measures sustained bilateral pad contact. A different task might care only about opening the drawer.

## Two trials worth inspecting

| Front RGB from Lucky Engine | Interpretation |
|---|---|
| ![Side-lit test](docs/frames/side-10.png) | **Side light, position 11.** The fixed model missed the center by 152.7 mm. The varied model missed by 2.1 mm and held both pads for 800 ms. The simple color rule was even more accurate on this frame at 0.5 mm. |
| ![Glare test](docs/frames/glare-21.png) | **Glare, position 22.** The varied model missed by 33.2 mm. Replacing the target with the true position opened the drawer by 105 mm. |

The web explorer numbers positions 1–32. Filenames and CSV IDs are zero-based.

## How it works

1. [scene.py](scene.py) authors the fixture, cameras, gripper, and lights in **Lucky Engine 2026.3** via the editor's local MCP interface. [collect.py](collect.py) captures 384 × 192 RGB frames with `capture_scene_camera` in Edit mode. These use the independent deferred renderer. The site cover is a separate Play-mode viewport capture.
2. [evaluate.py](evaluate.py) crops a fixed region, averages eight horizontal bands and preserves each column. Each 1D CNN predicts a heatmap along the rail. Each ensemble averages logits from seeds 21, 50, and 97, then refines the peak locally. Camera geometry converts pixels to lateral position at a known depth. The untrained color rule uses red excess. Ground truth enters training labels and evaluation, never the RGB estimators.
3. [dynamics.py](dynamics.py) constructs a **separate Python MuJoCo** contact model with a sliding drawer, force-limited Cartesian wrist and two independent fingers. The wrist approaches one predicted position, closes and pulls. Only joint controls drive the 1 kHz simulation. The controller receives no correction after its initial target. The drawer has no actuator. The control run repeats the same trajectory policy with the known position.
4. [replay.py](replay.py) feeds the measured joint states back into Lucky Engine for a second view under a common inspection light. [ContactReplay.cs](ContactReplay.cs) provides in-editor playback. No video frames are used to train the models.

This isolates one coordinate in one purpose-built scene with fixed depth, height, material and camera calibration. The four views per pose are correlated. The 128 truth tests repeat 32 geometries and are a control, not independent evidence of generalization. Proxy collision geometry omits cosmetic detail. There is no real-robot validation. A next test would add another camera and reserve entirely new materials and light arrangements.

## Reproduce from the saved images

Tested on Windows with CPython 3.14.7 and CPU PyTorch. Run from the repository root in a virtual environment. No editor or GPU is necessary to reproduce the analysis on the included frames.

```powershell
python -m pip install -r requirements.txt
python verify.py
python evaluate.py
python verify.py
python -m http.server 8000 --bind 127.0.0.1 --directory docs
```

Open [the local explorer](http://127.0.0.1:8000/). The verifier checks the acquisition plan, all 448 PNGs, every logged pose error, simulated contacts and pass counts. Evaluation retrains six networks and rewrites the results. A second run on the original CPU setup reproduced all three output tables byte for byte. Floating-point differences may change predictions across systems.

- [Acquisition manifest](data/manifest.csv) includes camera frame paths, positions in metres and key light settings.
- [Per-seed predictions](data/per_seed_mm.csv) are in millimetres.
- [Trial table](docs/trials.csv) has a row per image and method. `open_mm` is rail travel at 2.6 s. `contact_ms` counts bilateral contact ticks during the pull. `ok` encodes the joint pass criterion.
- [Summary](docs/summary.json) includes mean and 95th-percentile absolute errors.

## Open the project in Lucky Engine

Use [Lucky Engine 2026.3](https://luckyrobots.com/download) and the [.NET SDK required by the editor](https://docs.luckyrobots.com/2026.3/get-started/). The repository ships a scene generator so no proprietary engine files are redistributed.

1. Launch the [editor](https://docs.luckyrobots.com/2026.3/command-line/) with `LuckyEngine.exe --mcp=19430`. Create a **new blank** project called `LightLab` with the default `Main` scene. Use a dedicated project because the installer authors and saves this scene and writes its own C# script.
2. With the editor in Edit mode, run `python install.py` from the repository. It generates four traces from the CSV, builds the C# assembly, attaches the replay component, and saves the scene.
3. For a close-up editor view, close Lucky Engine, run `python frame_editor.py "C:\path\to\LightLab"` and reopen `LightLab.hproj`. The optional script adjusts the editor camera in that project's scene and user settings.
4. Press **Play**. The replay cycles through a side-light miss, its recovered grasp, a glare miss and its true-position control. Use **1–4** to select, **Space** to pause and **R** to restart. The component is a state replay. The solver runs in Python.

To reacquire the dataset, stop Play and run `python collect.py`, then `python evaluate.py` and `python verify.py` in a fresh checkout. Reacquisition replaces the bundled images. Renderer and driver differences may affect the numbers. For the film, run `python replay.py` with an empty `render/` directory, then `python film.py`. The captions and case selections refer to the published run. Review them if regenerating data.
