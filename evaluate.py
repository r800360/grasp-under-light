"""Train matched 1D heatmap CNNs and run contact tests. No pose, seed or lighting inputs to vision."""
import csv
import json
import math
from collections import defaultdict

import numpy as np
from PIL import Image
import torch
from torch import nn

from collect import DATA, ROOT, N
from dynamics import rollout
from scene import LIGHTS

SEEDS = (21, 50, 97)
PIXELS_PER_M = 96. / math.tan(math.pi/8) / (.46-.063)
XS = (torch.arange(192, dtype=torch.float32) - 95.5) / PIXELS_PER_M
OUT = ROOT / "docs"


def image(row):
    with Image.open(ROOT / row["image"]) as im:
        crop = np.asarray(im.convert("RGB"), dtype=np.float32)[64:128, 96:288]
    # Reduce each eight-row band to its mean RGB, preserving lateral resolution.
    return torch.from_numpy(crop.reshape(8, 8, 192, 3).mean(1).transpose(0, 2, 1).reshape(24, 192)/255.)


def heatmap_net():
    return nn.Sequential(nn.Conv1d(24, 24, 5, padding=2), nn.ReLU(),
                         nn.Conv1d(24, 24, 7, padding=3), nn.ReLU(),
                         nn.Conv1d(24, 16, 7, padding=6, dilation=2), nn.ReLU(),
                         nn.Conv1d(16, 1, 5, padding=2))


def fit(rows, seed):
    torch.manual_seed(seed)
    net = heatmap_net()
    images = torch.stack([image(r) for r in rows])
    x = torch.tensor([float(r["x_m"]) for r in rows])
    # 4 mm soft labels. Exact camera projection is only used for labels and decoding.
    y = torch.softmax(-.5*((XS[None, :]-x[:, None])/.004)**2, dim=1)
    opt = torch.optim.AdamW(net.parameters(), lr=.003)
    for _ in range(26):
        for i in torch.randperm(len(rows)).split(32):
            opt.zero_grad()
            logits = net(images[i])[:, 0]
            loss = -(y[i]*torch.log_softmax(logits, dim=1)).sum(1).mean()
            loss.backward()
            opt.step()
    return net.eval()


def decode(logits):
    # Search the known workspace only. Refine the peak with a local soft argmax.
    scores = logits.masked_fill(XS.abs() > .118, -torch.inf)
    mode = XS[scores.argmax(1)]
    scores = scores.masked_fill((XS - mode[:, None]).abs() > .010, -torch.inf)
    return (torch.softmax(scores, dim=1) * XS).sum(1).numpy()


def train(train_rows, test_rows):
    x = torch.stack([image(r) for r in test_rows])
    predictions = {}
    for name in ("fixed", "varied"):
        rows = [r for r in train_rows if r["light"] == name]
        assert len(rows) == N
        logits = []
        for seed in SEEDS:
            net = fit(rows, seed)
            with torch.no_grad():
                logits.append(net(x)[:, 0])
            print("fit", name, seed, flush=True)
        predictions[name] = decode(torch.stack(logits).mean(0))
        for seed, scores in zip(SEEDS, logits):
            predictions[f"{name}_{seed}"] = decode(scores)
    # Untrained color baseline. Peak of column-wise red excess in a 13-pixel window.
    rgb = x.reshape(-1, 8, 3, 192)[:, 3:5].mean(1)
    red = torch.relu(rgb[:, 0] - torch.maximum(rgb[:, 1], rgb[:, 2]))
    score = nn.functional.avg_pool1d(red[:, None], 13, stride=1, padding=6)[:, 0]
    predictions["color"] = decode(score*35)
    return predictions


def summary(rows):
    result = {}
    for light in [*LIGHTS, "all"]:
        result[light] = {}
        for name in ("fixed", "varied", "color", "truth"):
            sub = [r for r in rows if r["method"] == name and (light == "all" or r["light"] == light)]
            errors = [r["error_mm"] for r in sub]
            result[light][name] = {
                "n": len(sub), "passes": sum(r["ok"] for r in sub),
                "mae": round(float(np.mean(errors)), 3), "p95": round(float(np.percentile(errors, 95)), 3),
            }
    return result


def evaluate():
    torch.set_num_threads(3)
    torch.use_deterministic_algorithms(True)
    with (DATA / "manifest.csv").open() as f:
        rows = list(csv.DictReader(f))
    train_rows = [r for r in rows if r["light"] in ("fixed", "varied")]
    test = [r for r in rows if r["light"] in LIGHTS]
    assert len(test) == 128 and len(train_rows) == 320
    assert not {r["x_m"] for r in train_rows} & {r["x_m"] for r in test}
    preds = train(train_rows, test)
    results, seeds = [], []
    for i, r in enumerate(test):
        x = float(r["x_m"])
        common = dict(light=r["light"], id=int(r["id"]), x_mm=round(x*1000, 4))
        for name in ("fixed", "varied", "color", "truth"):
            est = round(float(preds[name][i]), 8) if name != "truth" else x
            measurements, _ = rollout(x, est)
            results.append(dict(**common, method=name, estimate_mm=round(est*1000, 5),
                                error_mm=round(1000*abs(x-est), 4), **measurements))
        seeds.append(dict(**common, **{k: round(float(v[i])*1000, 5) for k, v in preds.items() if "_" in k}))
    for filename, table in ((OUT / "trials.csv", results), (DATA / "per_seed_mm.csv", seeds)):
        with filename.open("w", newline="") as f:
            writer = csv.DictWriter(f, fieldnames=list(table[0]))
            writer.writeheader()
            writer.writerows(table)
    stats = summary(results)
    (OUT / "summary.json").write_text(json.dumps(stats, indent=2)+"\n")
    for light, d in stats.items():
        print(light, "  ".join(f"{k}: {v['passes']}/{v['n']}  {v['mae']}mm" for k, v in d.items()))


if __name__ == "__main__":
    evaluate()
