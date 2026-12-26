"""Acquire real RGB frames from the live Lucky Engine scene and log all settings."""
import csv
import random
from pathlib import Path

from scene import setup, light, LIGHTS

ROOT = Path(__file__).parent
DATA = ROOT / "data"
FRAMES = ROOT / "docs" / "frames"
N = 160


def positions():
    # Random within 32 non-overlapping bins across a 224 mm rail. All lights use
    # the exact same list. Training and evaluation never share an x coordinate.
    rng = random.Random(412)
    return [round(-.112+(i+rng.uniform(.12, .88))*.007, 6) for i in range(32)]


def samples():
    rng = random.Random(702)
    held_out = positions()
    for i in range(N):
        x = round(rng.uniform(-.115, .115), 6)
        while min(abs(x-test) for test in held_out) < .0005:
            x = round(rng.uniform(-.115, .115), 6)
        r = rng.uniform
        key = ((r(-.44, .44), r(.13, .58), r(.18, .62)),
               tuple(r(.17, 1.) for _ in range(3)), r(1., 6.))
        yield "fixed", i, x, LIGHTS["studio"]
        yield "varied", i, x, key
    for k, config in LIGHTS.items():
        for i, x in enumerate(held_out):
            yield k, i, x, config


if __name__ == "__main__":
    b = setup()
    print("Lucky Engine", b.state["engine_version"], b.state["generated_source_commit"], flush=True)
    DATA.mkdir(exist_ok=True)
    FRAMES.mkdir(exist_ok=True, parents=True)
    (DATA / "train").mkdir(exist_ok=True)
    with (DATA / "manifest.csv").open("w", newline="") as f:
        log = csv.writer(f)
        log.writerow(["light", "id", "x_m", "key_x", "key_y", "key_z", "r", "g", "b", "intensity", "image"])
        for j, (key, i, x, config) in enumerate(samples()):
            path = (DATA / "train" if key in ("fixed", "varied") else FRAMES) / f"{key}-{i:02}.png"
            b.pose(x)
            light(b, config)
            path.write_bytes(b.capture())
            log.writerow([key, i, x, *config[0], *config[1], config[2], path.relative_to(ROOT).as_posix()])
            if j % 32 == 0:
                print(j, path.name, flush=True)
                f.flush()
    light(b, "studio")
    b.pose(.022, 0., .022, .095)
