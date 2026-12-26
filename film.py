"""Assemble the silent 70-second case study from Lucky Engine PNGs. Run after replay.py."""
from functools import lru_cache
from pathlib import Path
import csv
import json
import math
import subprocess
import sys

import imageio_ffmpeg
from PIL import Image, ImageDraw, ImageFont

W, H, FPS = 1280, 720, 25
DARK, PAPER, GRAY = "#0a191f", "#f0f5ef", "#acbfbe"
TEAL, GOLD, GRID = "#74e2ce", "#ff9967", "#31464b"
P = Path("docs")
R = Path("render")
ROWS = list(csv.DictReader((P/"trials.csv").open()))
SUM = json.loads((P/"summary.json").read_text())
TRACES = {name: json.loads((R/name/"trace.json").read_text())
          for name in ("fixed", "varied", "miss", "truth")}


@lru_cache(maxsize=60)
def font(size, style):
    fonts = ("segoeui.ttf", "segoeuib.ttf", "consola.ttf") if sys.platform == "win32" else (
        "DejaVuSans.ttf", "DejaVuSans-Bold.ttf", "DejaVuSansMono.ttf")
    return ImageFont.truetype(fonts[style], size)


def label(x, y, txt, size=22, color=PAPER, style=0, anchor="lt"):
    draw.text((x, y), txt, font=font(size, style), fill=color, anchor=anchor)


def line(x, y, u, v, color=GRID, stroke=1):
    draw.line((x, y, u, v), color, stroke)


@lru_cache(maxsize=28)
def resized(path, w, h):
    with Image.open(path) as source:
        return source.convert("RGB").resize((w, h), Image.Resampling.LANCZOS)


def section(num, tag, headline):
    draw.rectangle((54, 41, 66, 53), fill=TEAL)
    label(80, 40, "GRASP UNDER LIGHT    /    "+tag.upper(), 19, TEAL, 2)
    label(W-54, 40, f"{num:02}  /  07", 19, GRAY, 2, "rt")
    label(52, 83, headline, 43, PAPER, 1)


def footer(text, second):
    line(55, 602, 1225, 602)
    label(55, 622, text, 26, PAPER, 1)
    label(55, 666, second, 21, GRAY)


def scale(v):
    a = max(0, min(1, v))
    return a*a*(3-2*a)


def side(t, truth=False):
    if truth:
        a, b = "miss", "truth"
        names = ("Varied training", "True position")
        section(7, "Control run    /    glare", "Change only the target position.")
        note = "The same gripper opens the drawer when given the true position."
    else:
        a, b = "fixed", "varied"
        names = ("Fixed training light", "Varied training light")
        section(4, "Contact replay    /    side light", "Two predictions. One controller.")
        note = "A pass needs 80 mm of travel and both pads touching for 640 of 800 ms."
    j = round(min(130, max(0, (t-.35)*25)))
    for k, (shot, name, color) in enumerate(zip((a, b), names, (GOLD, TEAL))):
        x = 55+596*k
        label(x, 165, name, 26, color, 1)
        im.paste(resized(R/shot/f"{j:03}.png", 574, 323), (x, 208))
        states = TRACES[shot]
        mm = max(0, states[j*2][1]*1000)
        # Contact times are final trial statistics, never subsampled from the displayed trace.
        light, ix, method = (("glare", 21, ("varied", "truth")[k]) if truth
                             else ("side", 10, ("fixed", "varied")[k]))
        selected = next(row for row in ROWS if row["light"] == light and int(row["id"]) == ix
                        and row["method"] == method)
        contact = selected["contact_ms"] if j >= 119 else "..."
        label(x, 550, f"Travel {mm:5.1f} mm   |   Both pads {contact} ms", 21, color, 2)
    footer(note, "MuJoCo motion replayed at half speed in Lucky Engine under a common inspection light.")


def sensor(t, fail=False):
    key, idx = ("glare", 21) if fail else ("side", 10)
    section(6 if fail else 3, "RGB input    /    "+("glare" if fail else "side light"),
            "Glare can still hide the handle." if fail else "Where does each model aim?")
    x0, y0 = 55, 176
    im.paste(resized(P/"frames"/f"{key}-{idx:02}.png", 768, 384), (x0, y0))
    trials = [r for r in ROWS if r["light"] == key and int(r["id"]) == idx]
    positions = (("True position", PAPER, trials[3]), ("Varied training", GOLD, trials[1])) if fail else (
        ("True position", PAPER, trials[3]), ("Fixed training", GOLD, trials[0]), ("Varied training", TEAL, trials[1]))
    for k, (title, color, row) in enumerate(positions):
        if t < k*1.28:
            continue
        x = round(x0+384+float(row["estimate_mm"])*1.16758)
        if k == 2 or (k == 1 and fail):
            line(x, 407, x, 516, DARK, 8)
            draw.polygon([(x, 393), (x-13, 413), (x+13, 413)], DARK)
            line(x, 407, x, 514, color, 4)
            draw.polygon([(x, 397), (x-9, 411), (x+9, 411)], color)
        else:
            line(x, 219, x, 327, DARK, 8)
            draw.polygon([(x, 341), (x-13, 321), (x+13, 321)], DARK)
            line(x, 220, x, 327, color, 4)
            draw.polygon([(x, 337), (x-9, 323), (x+9, 323)], color)
        y = 208+k*112
        label(864, y, title, 23, color, 1)
        val = float(row["estimate_mm"]) if k == 0 else float(row["error_mm"])
        label(863, y+37, f"{val:.1f} mm"+(" error" if k else ""), 34, PAPER, 1)
    if fail:
        footer("The varied model misses by 33.2 mm on this frame.", "A repeat with the known handle position tests whether the approach can work.")
    else:
        footer("The fixed model aims to the right while the handle sits left of center.",
               "Both models use this exact 384 × 192 RGB frame. Arrows mark horizontal positions.")


def frame(n):
    global im, draw
    t = n/FPS
    im = Image.new("RGB", (W, H), DARK)
    draw = ImageDraw.Draw(im)
    if t < 6:
        j = min(130, round(t*25))
        im.paste(resized(R/"hero"/f"{j:03}.png", W, H))
        veil = Image.new("L", (1, H))
        veil.putdata([int(226*max(0, 1-y/370, (y-468)/245)) for y in range(H)])
        im.paste(DARK, (0, 0, W, H), veil.resize((W, H)))
        label(54, 47, "ROHAN SACHDEVA    /    ROBOT PERCEPTION", 20, TEAL, 2)
        label(50, 91, "Grasp Under Light", 66, PAPER, 1)
        label(54, 603, "Can a change in lighting break a grasp?", 37, PAPER, 1)
        label(56, 665, "Lucky Engine 2026.3   /   PyTorch   /   MuJoCo", 21, GRAY, 2)
    elif t < 14:
        section(1, "Experiment", "One drawer, four lighting conditions.")
        for k, (key, title) in enumerate(zip(("studio", "side", "ice", "glare"), ("Studio", "Side light", "Cool light", "Glare"))):
            x, y = 55+(k%2)*407, 165+(k//2)*208
            im.paste(resized(P/"frames"/f"{key}-10.png", 391, 196), (x, y))
            draw.rectangle((x, y, x+126, y+31), fill=DARK)
            label(x+8, y+6, title, 18, PAPER, 1)
        for i, (num, txt) in enumerate((("32", "handle positions"), ("× 4", "lights per position"), ("128", "paired tests"))):
            y = 183+126*i
            label(911, y, num, 53, TEAL, 1)
            label(913, y+69, txt, 23)
        footer("The gripper starts from the same pose on every trial.",
               "Lucky Engine renders the RGB input. Only the key light changes within a matched set.")
    elif t < 22:
        section(2, "Training", "Give one model a wider range of light.")
        idx = [0, 1, 2, 7, 27, 31, 40, 67, 84, 105][min(9, int((t-14)*1.25))]
        for i, (key, name, col) in enumerate((("fixed", "Fixed light", GOLD), ("varied", "Randomized light", TEAL))):
            x = 55+596*i
            label(x, 172, name, 28, col, 1)
            im.paste(resized(Path("data/train")/f"{key}-{idx:02}.png", 574, 287), (x, 221))
            label(x, 536, "160 frames   /   3 training seeds", 21, GRAY, 2)
        footer("The two sets share every training position. Test positions are held out.",
               "Each ensemble predicts a 1D heatmap of the handle center from RGB alone.")
    elif t < 29:
        sensor(t-22)
    elif t < 37:
        side(t-29)
    elif t < 47:
        section(5, "Results", "23 more grasps passed with varied lighting.")
        for x, name, col in ((258, "Fixed training", GOLD), (724, "Varied training", TEAL)):
            label(x, 169, name, 22, col, 1)
        for i, (k, name) in enumerate(zip(("studio", "side", "ice", "glare", "all"), ("Studio", "Side light", "Cool light", "Glare", "Total"))):
            y = 222+i*70
            if i == 4:
                line(55, y-15, 1225, y-15)
            label(55, y, name, 25, PAPER, 1)
            for j, (key, col) in enumerate((("fixed", GOLD), ("varied", TEAL))):
                a = SUM[k][key]
                start = 258+466*j
                line(start, y+14, start+294, y+14, GRID, 17)
                end = int(294*a["passes"]/a["n"]*scale((t-37-i*.14)/1.1))
                if end:
                    line(start, y+14, start+end, y+14, col, 17)
                label(start+315, y+2, f'{a["passes"]}/{a["n"]}', 23, col, 2)
        footer("Mean absolute error fell from 26.53 to 3.75 mm across the 128 inputs.",
               "Every fixed-light success was retained. Ten of the 14 remaining misses occurred under glare.")
    elif t < 54:
        sensor(t-47, True)
    elif t < 62:
        side(t-54, True)
    else:
        label(56, 61, "GRASP UNDER LIGHT    /    ROHAN SACHDEVA", 20, TEAL, 2)
        im.paste(resized(R/"hero"/"112.png", 636, 358), (589, 155))
        label(51, 149, "128 / 128", 74, PAPER, 1)
        label(55, 247, "passes with the true position", 28, TEAL, 1)
        label(54, 330, "Next experiment", 24, PAPER, 1)
        label(55, 378, "Can a second camera recover", 27)
        label(55, 419, "the grasps lost to glare?", 27)
        label(55, 535, "Simulation only   /   One drawer   /   One lateral coordinate", 22, GRAY)
        footer("Explore every trial and inspect the code.", "r800360.github.io/grasp-under-light/")
    line(0, H-3, int(W*(n+1)/(70*FPS)), H-3, TEAL, 5)
    return im


def encode():
    ff = imageio_ffmpeg.get_ffmpeg_exe()
    args = [ff, "-v", "error", "-y", "-f", "rawvideo", "-pixel_format", "rgb24", "-s", f"{W}x{H}",
            "-r", str(FPS), "-i", "-", "-an", "-vcodec", "libx264", "-threads", "5", "-preset", "fast",
            "-crf", "17", "-pix_fmt", "yuv420p", "-movflags", "+faststart", str(P/"grasp-under-light.mp4")]
    proc = subprocess.Popen(args, stdin=subprocess.PIPE)
    for n in range(70*FPS):
        proc.stdin.write(frame(n).tobytes())
        if n % 250 == 0:
            print(n, flush=True)
    proc.stdin.close()
    assert proc.wait() == 0


if __name__ == "__main__":
    if "--check" in sys.argv:
        page = Image.new("RGB", (1280, 1800))
        for i, t in enumerate((3.45, 9, 18, 26, 35, 43, 51, 60, 66)):
            page.paste(frame(int(t*FPS)).resize((640, 360)), (i%2*640, i//2*360))
        page.save(R/"check.jpg", quality=92)
    else:
        encode()
