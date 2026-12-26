"""Populate the dedicated LightLab project and install native C# replay controls."""
import csv
from pathlib import Path

from dynamics import rollout
from engine import rpc
from replay import SHOTS, park
from scene import setup, light

HERE = Path(__file__).parent


def numbers(vals):
    return ", ".join(f"{v:.8f}f" for v in vals)


def table(bench):
    groups = ["drawer", "handle", "wrist", "jawL", "jawR"]
    src = ["namespace LightLab {", "using Hazel;", "internal static class StateTable {",
           "internal static readonly (string name, Vector3 offset, int group)[] Geometry = {"]
    for name, (group, coords) in bench.parts.items():
        src.append(f'("{name}", new Vector3({numbers(coords)}), {groups.index(group)}),')
    src += ["};", "internal static readonly float[][] Clips = {"]
    with (HERE / "docs/trials.csv").open() as f:
        rows = list(csv.DictReader(f))
    handles = []
    for label in ("fixed", "varied", "miss", "truth"):
        key, ix, method = SHOTS[label]
        row = next(r for r in rows if r["light"] == key and r["method"] == method and int(r["id"]) == ix)
        x = float(row["x_mm"])/1000.
        handles.append(x)
        result, trace = rollout(x, float(row["estimate_mm"])/1000., trace=True)
        assert result["ok"] == int(row["ok"])
        src.append("new float[] {")
        for step in trace:
            src.append(numbers(step[1:6])+",")
        src.append("},")
    src += ["};", "internal static readonly float[] Handles = {"+numbers(handles)+"};", "}}"]
    return "\n".join(src)


def save(bench):
    ctx = bench.state["context_id"]
    check = rpc("scene_authoring", context_id=ctx, request={
        "schema_version": 1, "action": "inspect", "entities": list(bench.ids.values())})["native"]
    guards = [dict(entity_id=r["entity_id"], fingerprint=r["fingerprint"]) for r in check["entities"]]
    result = rpc("authoring_save", context_id=ctx, expected=check["stamp"], preconditions=guards)
    assert result["native"]["scene_saved"], str(result)[:450]


def install():
    b = setup()
    park(b)
    light(b, ((.42, .55, .19), (.6, .9, 1.), 4.))
    b.prop("Camera", "Camera", Primary=False)
    b.prop("Review", "Camera", Primary=True)
    b.flush()
    src = b.project / "Assets/Scripts/Client/Source"
    script = src / "ContactReplay.cs"
    if not script.exists():
        print(rpc("create_script", scriptName="ContactReplay", namespaceName="LightLab"))
    if not script.is_file():
        raise RuntimeError(f"Expected engine script template at {script}")
    script.write_text((HERE / script.name).read_text()+"\n"+table(b), encoding="utf8")
    msg = rpc("build_script_assembly")
    print(str(msg)[:1000])
    if "error CS" in str(msg):
        raise RuntimeError("Compile failed")
    b.add("Contact playback", (0, 0, 0))
    entity = b.ids["Contact playback"]
    if "ScriptComponent" not in rpc("get_entity_properties", entityID=entity):
        print(rpc("add_component", entityID=entity, componentType="Script", meshHandle="LightLab.ContactReplay"))
    save(b)
    print("Saved Main.hscene. Press Play in Lucky Engine.")


if __name__ == "__main__":
    install()
