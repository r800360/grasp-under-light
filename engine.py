"""Lucky Engine 2026.3 live authoring. No UI scripting or dataset service."""
import base64
import json
import os
import re
import socket
from pathlib import Path

PORT = int(os.environ.get("LUCKY_PORT", "19430"))
_connection = None


def rpc(method, **args):
    """One newline-delimited JSON-RPC request per response over editor MCP."""
    global _connection
    if _connection is None:
        sock = socket.create_connection(("127.0.0.1", PORT), timeout=60)
        sock.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)
        _connection = sock.makefile("rwb")
    call = dict(name=method, arguments=args)
    body = json.dumps(dict(jsonrpc="2.0", id=1, method="tools/call", params=call)).encode()
    _connection.write(body+b"\n")
    _connection.flush()
    message = json.loads(_connection.readline())
    if "error" in message:
        raise RuntimeError(message["error"])
    result = message["result"]
    if "content" in result:
        text = result["content"][0]["text"]
        if result.get("isError"):
            raise RuntimeError(text[:500])
        result = json.loads(text)
    if not result.get("ok", True):
        raise RuntimeError(str(result)[:500])
    return result.get("result", result)


def vec(v):
    if isinstance(v, (tuple, list)):
        return " ".join(f"{n:.8f}" for n in v)
    return str(v).lower()


class Bench:
    def __init__(self):
        self.state = rpc("authoring_state")["native"]
        self.project = Path(self.state["project_root"])
        if self.project.name != "LightLab" or Path(self.state["scene_path"]).name != "Main.hscene":
            raise RuntimeError("Open the dedicated LightLab project, Main scene in Edit mode.")
        self.ids = {e["name"]: e["uuid"] for e in rpc("harness/get_scene_state", format="entity_list")["entities"]}
        self.queue = []
        self.parts = {}

    def add(self, label, xyz, component=None, **mesh):
        if label not in self.ids:
            x, y, z = xyz
            msg = rpc("create_game_object" if mesh else "create_entity", name=label, x=x, y=y, z=z, **mesh)
            self.ids[label] = re.search(r"UUID: (\d+)", msg)[1]
            if component:
                rpc("add_component", entityID=self.ids[label], componentType=component)

    def prop(self, label, comp, **kwargs):
        for field, value in kwargs.items():
            self.queue.append(dict(entityID=self.ids[label], componentName=comp, propertyName=field, value=vec(value)))

    def move(self, label, xyz):
        self.prop(label, "Transform", Translation=xyz)

    def flush(self):
        if self.queue:
            msg = rpc("batch_set_entity_property", operations=self.queue)
            if f"{len(self.queue)} succeeded, 0 failed" not in msg:
                raise RuntimeError(msg)
            self.queue.clear()

    def capture(self, camera="Camera", w=384, h=192):
        self.flush()
        return base64.b64decode(rpc("capture_scene_camera", entityID=self.ids[camera], width=w, height=h))

    def box(self, name, center, size, finish, part="fixed", shape="Cube"):
        # dimensions in mm, engine transforms in metres
        xyz = tuple(x/1000 for x in center)
        a, b, c = (s/1000 for s in size)
        r, g, blue, metal, rough = finish
        self.add(name, xyz, shape=shape, scaleX=a, scaleY=b, scaleZ=c, colorR=r, colorG=g,
                 colorB=blue, metalness=metal, roughness=rough, addCollider=False)
        if part != "fixed":
            self.parts[name] = (part, xyz)

    def pose(self, handle, travel=0, x=.34, z=.215, left=.031, right=.031):
        # Engine +Y is up, +Z points out of drawer. q values from dynamics.py in metres.
        transforms = {"jawL": (x-left, z), "jawR": (x+right, z), "wrist": (x, z),
                      "handle": (handle, travel), "drawer": (0, travel)}
        for label, (group, (u, v, w)) in self.parts.items():
            dx, dz = transforms[group]
            self.move(label, (u+dx, v, w+dz))
        self.flush()
