"""Resimulate selected rows and render their measured states through Lucky Engine."""
import csv
import json
import sys
from pathlib import Path

from dynamics import rollout
from scene import setup, light, look

SHOTS = {
    "hero": ("side", 10, "varied"),
    "fixed": ("side", 10, "fixed"),
    "varied": ("side", 10, "varied"),
    "miss": ("glare", 21, "varied"),
    "truth": ("glare", 21, "truth"),
}
RENDER = Path("render")


def shoot(b, name, rows):
    key, pose, method = SHOTS[name]
    row = next(r for r in rows if r["light"] == key and int(r["id"]) == pose and r["method"] == method)
    x, target = float(row["x_mm"])/1000, float(row["estimate_mm"])/1000
    result, trajectory = rollout(x, target, trace=True)
    assert all(abs(float(row[k])-v) < .002 for k, v in result.items())
    folder = RENDER / name
    folder.mkdir(parents=True, exist_ok=True)
    (folder / "trace.json").write_text(json.dumps(trajectory))
    # Use one inspection light for every replay. The predictor only sees the
    # original RGB frame in docs/frames, acquired before the grasp.
    light(b, ((.42, .55, .19), (.6, .9, 1.), 4.))
    if name in ("fixed", "varied"):
        look(b, (.016, .602, .31), (.012, .14, .093))
    elif name != "hero":
        look(b, (.236, .525, .232), (.040, .14, .097))
    for j in range(131):
        dest = folder / f"{j:03}.png"
        if dest.exists():
            continue
        _, d, u, v, left, right, _ = trajectory[2*j]
        b.pose(x, d, u, v, left, right)
        if name == "hero":
            f = j/130
            look(b, (.42-.16*f, .352+.063*f, .464-.14*f), (.018-.055*f, .138, .080+.060*f))
            size = (1600, 900)
        else:
            size = (960, 540)
        dest.write_bytes(b.capture("Review", *size))
        if j % 25 == 0:
            print(name, j, flush=True)


def park(b):
    light(b, "studio")
    look(b, (.36, .34, .45), (-.023, .135, .09))
    b.pose(-.039286, 0., -.03715879, .078)


if __name__ == "__main__":
    b = setup()
    with open("docs/trials.csv") as f:
        rows = list(csv.DictReader(f))
    for shot in sys.argv[1:] or SHOTS:
        shoot(b, shot, rows)
    park(b)
