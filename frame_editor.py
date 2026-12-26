"""Optional. Set a useful editor view in a closed, dedicated LightLab project."""
import math
from pathlib import Path
import re
import sys


def frame(project):
    if project.name != "LightLab" or not (project/"LightLab.hproj").exists():
        raise ValueError("Expected the dedicated LightLab project")
    origin = (-.026, .141, .084)
    eye = (.281, .329, .37)
    x, y, z = (a-b for a, b in zip(eye, origin))
    view = dict(Position=list(eye), FocalPoint=list(origin), Distance=math.dist(eye, origin),
                Pitch=math.atan2(y, math.hypot(x, z)), Yaw=-math.atan2(x, z))
    for target, header in [(project/"Assets/Scenes/Main.hscene", "  EditorCamera:"),
                           (project/"LightLab.hproj.user", "      Cameras:")]:
        if not target.exists():
            continue
        before, sep, rest = target.read_text(encoding="utf8").partition(header)
        assert sep
        for k, v in view.items():
            rest, count = re.subn(r"(?m)^([ ]+"+k+r": ).*$", lambda m: m[1]+str(v), rest, count=1)
            assert count == 1
        target.write_text(before+sep+rest, encoding="utf8")


if __name__ == "__main__":
    frame(Path(sys.argv[1]).resolve())
