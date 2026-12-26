"""Recheck logged predictions against a fresh dynamics run without starting the editor."""
import csv
import json
from collections import Counter
from math import isclose
from pathlib import Path

from PIL import Image

from collect import DATA, ROOT, samples
from dynamics import rollout


def verify():
    samples_by_key = {}
    with (DATA / "manifest.csv").open() as f:
        for row, planned in zip(csv.DictReader(f), samples(), strict=True):
            light, index, x, (xyz, rgb, level) = planned
            assert (light, index) == (row["light"], int(row["id"]))
            for key, val in zip("x_m key_x key_y key_z r g b intensity".split(), [x, *xyz, *rgb, level]):
                assert float(row[key]) == val
            with Image.open(ROOT / row["image"]) as im:
                assert im.size == (384, 192)
                im.verify()
            samples_by_key[light, index] = x
    assert len(samples_by_key) == 448
    seen = set()
    table = {}
    hypotheses = {}
    with (ROOT / "docs/trials.csv").open() as f:
        for row in csv.DictReader(f):
            key, index, method = row["light"], int(row["id"]), row["method"]
            token = (key, index, method)
            assert token not in seen
            seen.add(token)
            x = samples_by_key[key, index]
            assert isclose(x*1000, float(row["x_mm"]))
            est = float(row["estimate_mm"])/1000.
            assert abs(abs(x-est)*1000-float(row["error_mm"])) < .00011
            if method == "truth":
                assert isclose(x, est)
            metrics, _ = rollout(x, est)
            for field, val in metrics.items():
                assert abs(float(row[field])-val) < .002, (token, field)
            table[token] = metrics["ok"]
            hypotheses.setdefault(method, []).append(metrics["ok"])
    assert len(table) == 512
    paired = Counter((table[k, i, "fixed"], table[k, i, "varied"])
                     for k, i, m in table if m == "truth")
    print("Verified 448 RGB files and 512 model, baseline and control runs.")
    print("Pass counts", {k: sum(v) for k, v in hypotheses.items()})
    print("Paired outcomes (fixed, varied)", dict(paired))
    stats = json.loads((ROOT / "docs/summary.json").read_text())
    for key in stats:
        for method, entry in stats[key].items():
            vals = [v for (k, i, m), v in table.items() if m == method and key in ("all", k)]
            assert (len(vals), sum(vals)) == (entry["n"], entry["passes"])


if __name__ == "__main__":
    verify()
