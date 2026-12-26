"""Author a small machine-vision workcell in an empty Lucky Engine project."""
import math
from pathlib import Path

from engine import Bench

INK = (.024, .034, .047, .26, .35)
RUBBER = (.017, .022, .024, .03, .68)
STEEL = (.34, .40, .45, .62, .27)
SHELL = (.54, .58, .56, .18, .34)
WHITE = (.70, .74, .72, .12, .30)
BLUE = (.055, .122, .14, .10, .35)
EDGE = (.074, .19, .22, .32, .28)
GOLD = (.8, .165, .033, .35, .32)
ORANGE = (.85, .235, .026, .18, .30)

# Key position (m), RGB radiance, intensity. Fixed ambient, sun, exposure and camera.
LIGHTS = {
    "studio": ((-.36, .52, .59), (1., .94, .87), 5.0),
    "side": ((.33, .20, .17), (1., .71, .40), 4.0),
    "ice": ((-.16, .27, .32), (.19, .62, 1.), 3.0),
    "glare": ((.07, .16, .235), (1., .91, .75), 6.0),
}


def light(b, key):
    xyz, rgb, intensity = LIGHTS[key] if isinstance(key, str) else key
    b.move("Key", xyz)
    b.prop("Key", "PointLight", Radiance=rgb, Intensity=intensity, Radius=2.)
    b.flush()


def look(b, eye, target, camera="Review"):
    x, y, z = (a-t for a, t in zip(eye, target))
    b.move(camera, eye)
    b.prop(camera, "Transform", Rotation=(-math.atan2(y, math.hypot(x, z)), math.atan2(x, z), 0))
    b.flush()


def setup():
    b = Bench()
    b.add("Review", (.5, .4, .6), "Camera")
    b.add("Key", (.18, .4, .44), "PointLight")
    b.prop("Sky Light", "SkyLight", Intensity=.24)
    b.prop("Directional Light", "Transform", Rotation=(-.85, .32, 0))
    b.prop("Directional Light", "DirectionalLight", Intensity=2.)
    look(b, (0., .14, .46), (0., .14, 0.), "Camera")
    look(b, (.39, .40, .47), (0, .142, .081))
    box = b.box
    # Case, open cavity, support surface and inlaid runner tracks.
    box("Deck", (0, -17, 105), (2100, 34, 1850), (.148, .178, .194, .06, .55))
    box("Backdrop", (0, 370, -500), (2100, 760, 20), (.14, .192, .222, .1, .58))
    box("Plinth", (0, 16, -142), (438, 30, 272), RUBBER)
    box("Bottom", (0, 38, -146), (460, 18, 312), SHELL)
    box("Top", (0, 242, -146), (460, 18, 312), SHELL)
    box("Back", (0, 140, -295), (438, 186, 14), INK)
    for side, s in (("L", -1), ("R", 1)):
        box("Case "+side, (s*219, 140, -146), (22, 186, 312), SHELL)
        box("Seal "+side, (s*207, 140, -108), (2, 182, 214), RUBBER)
        box("Rail "+side, (s*196, 109, -145), (24, 26, 255), STEEL)
        box("Slide "+side, (s*183, 109, -140), (6, 21, 230), INK, "drawer")
        box("Bin "+side, (s*176, 123, -139), (9, 112, 230), STEEL, "drawer")
        box("Liner "+side, (s*176, 180, -139), (10, 3, 230), SHELL, "drawer")
        for i, y in enumerate((70, 210)):
            box("Fastener "+side+str(i), (s*184, y, .6), (8, 8, 1.5), STEEL, "drawer")
            box("Inset "+side+str(i), (s*184, y, 1.5), (4.7, 1.6, .5), INK, "drawer")
        for i, y in enumerate((54, 226)):
            box("Cap "+side+str(i), (s*218, y, 10.3), (6, 6, 1), STEEL)
        box("Track "+side, (s*186, 2, 344), (10, 4, 628), INK)
        box("Inlay "+side, (s*186, 4, 344), (4, 1, 628), STEEL)
    box("Drawer face", (0, 140, -12), (410, 176, 24), BLUE, "drawer")
    box("Bin floor", (0, 69, -137), (350, 8, 226), INK, "drawer")
    box("Rear lip", (0, 123, -250), (348, 112, 8), STEEL, "drawer")
    box("Rim", (0, 224, .1), (405, 3, .6), EDGE, "drawer")
    box("Base strip", (0, 55, 0), (405, 3, 1), INK, "drawer")
    box("Index", (-160, 192, .5), (39, 3, 1), STEEL, "drawer")
    for i in range(3):
        box("Mark "+str(i), (147+i*8, 194, .5), (4, 11, 1), STEEL, "drawer")
    for i in range(-12, 13):
        box(f"Tick {i+12}", (i*10, 239, 10.6), (1, 8 if i%5 == 0 else 4, 1.5), INK)
    # 28 mm vertical pull, 50 mm deep. Stem and plate stay behind the fingertips.
    box("Foot", (0, 140, 2.5), (44, 90, 5), INK, "handle")
    box("Stem", (0, 140, 9), (23, 62, 8), STEEL, "handle")
    box("Pull", (0, 140, 38), (28, 70, 50), GOLD, "handle")
    box("Grip insert", (0, 140, 63.1), (15, 49, .4), ORANGE, "handle")
    for i in range(5):
        box(f"Ridge {i}", (0, 130+5*i, 63.45), (9, 1.25, .4), GOLD, "handle")
    # Linear gripper. The slide block is fixed to a robot carriage beyond the frame.
    box("Hand", (0, 140, 58), (124, 62, 40), WHITE, "wrist")
    box("Adapter", (0, 140, 87), (95, 50, 18), INK, "wrist")
    box("Motor", (0, 140, 127), (83, 49, 62), STEEL, "wrist")
    box("Cable sleeve", (0, 140, 170), (76, 43, 24), INK, "wrist")
    box("Carriage", (0, 140, 275), (55, 38, 190), SHELL, "wrist")
    box("Band", (0, 140, 73), (125, 63, 5), ORANGE, "wrist")
    box("Slot", (0, 140, 37), (110, 45, 4), RUBBER, "wrist")
    box("Spine", (0, 172, 55), (80, 3, 18), INK, "wrist")
    box("Indicator", (-24, 174, 55), (17, 2, 4), ORANGE, "wrist")
    for name, s in (("jawL", -1), ("jawR", 1)):
        box(name+" pad", (s*2, 140, 0), (4, 34, 32), RUBBER, name)
        box(name+" finger", (s*9, 140, 9), (10, 36, 50), STEEL, name)
        box(name+" guide", (s*11, 140, 29), (22, 44, 17), INK, name)
        box(name+" stripe", (s*11, 162, 30), (15, 1, 4), ORANGE, name)
    light(b, "studio")
    return b


if __name__ == "__main__":
    bench = setup()
    bench.pose(.022)
    for key in LIGHTS:
        light(bench, key)
        Path(f"{key}.png").write_bytes(bench.capture())
    light(bench, "studio")
    bench.pose(.022, 0., .022, .095)
    Path("review.png").write_bytes(bench.capture("Review", 960, 540))
