"""Small contact experiment, SI units. Lucky +y up becomes MuJoCo +z.
Lucky +z (drawer opening) becomes MuJoCo -y, preserving handedness.
"""
from functools import lru_cache

import mujoco as mj
import numpy as np


def finger(name, s):
    return f"""
    <body name="{name}">
      <joint name="{name}" type="slide" axis="{s} 0 0" range="0 .032" damping="3"/>
      <geom name="{name}_pad" pos="{s*.002} 0 0" size=".002 .016 .017" mass=".025"/>
      <geom name="{name}_link" pos="{s*.009} -.009 0" size=".005 .025 .018" mass=".075" friction=".3"/>
      <geom name="{name}_base" pos="{s*.011} -.029 0" size=".011 .0085 .022" mass=".05" friction=".3"/>
    </body>
    """


@lru_cache(maxsize=64)
def model(x):
    return mj.MjModel.from_xml_string(f"""
<mujoco model="Grasp under light">
  <option timestep=".001" integrator="implicitfast" cone="elliptic" impratio="5"/>
  <default>
    <geom type="box" friction=".95 .003 .0001" condim="3" solref=".004 1"/>
  </default>
  <worldbody>
    <body name="drawer" pos="0 0 .14">
      <joint name="rail" type="slide" axis="0 -1 0" range="0 .135" damping="6" frictionloss="1.5"/>
      <geom name="panel" pos="0 .012 0" size=".205 .012 .088" mass=".8"/>
      <geom name="plate" pos="{x} -.0025 0" size=".022 .0025 .045" mass=".06"/>
      <geom name="stem" pos="{x} -.009 0" size=".0115 .004 .031" mass=".02"/>
      <geom name="pull" pos="{x} -.038 0" size=".014 .025 .035" mass=".12"/>
    </body>
    <body name="wrist" pos="0 0 .14">
      <joint name="lateral" type="slide" axis="1 0 0"/>
      <joint name="reach" type="slide" axis="0 -1 0"/>
      <geom name="hand" pos="0 -.058 0" size=".062 .020 .031" mass="1.2"/>
      {finger("L", -1)}
      {finger("R", 1)}
    </body>
  </worldbody>
  <actuator>
    <position joint="lateral" kp="14000" kv="260" forcerange="-80 80"/>
    <position joint="reach" kp="12000" kv="240" forcerange="-45 45"/>
    <position joint="L" kp="1250" kv="20" forcerange="-16 16"/>
    <position joint="R" kp="1250" kv="20" forcerange="-16 16"/>
  </actuator>
</mujoco>""")


def ramp(t, start, duration):
    v = max(0, min(1, (t-start)/duration))
    return v*v*(3-2*v)


def rollout(x, target, trace=False):
    """Only model construction sees truth. Control gets one frozen image estimate."""
    m = model(x)
    d = mj.MjData(m)
    d.qpos[:] = [0., .34, .215, .031, .031]
    ids = [m.geom(n).id for n in ("pull", "L_pad", "R_pad")]
    hold_ticks = 0
    states = []
    for tick in range(2600):
        t = tick * .001
        lateral = .34 + (target-.34)*ramp(t, 0., .65)
        reach = .215 - .171*ramp(t, .67, .5) + .105*ramp(t, 1.57, .8)
        jaw = .031 - .028*ramp(t, 1.2, .27)
        d.ctrl[:] = (lateral, reach, jaw, jaw)
        mj.mj_step(m, d)
        pads = set()
        if d.ncon:
            for a, b in d.contact.geom:
                if a == ids[0]:
                    pads.add(b)
                elif b == ids[0]:
                    pads.add(a)
        both = ids[1] in pads and ids[2] in pads
        if both and tick >= 1570 and tick < 2370:
            hold_ticks += 1
        if trace and (tick % 10 == 0 or tick == 2599):
            states.append([tick+1, *d.qpos.tolist(), int(both)])
    travel = float(d.qpos[0])
    # Require displacement and sustained two-sided pad contact while pulling.
    return {"open_mm": round(1000*travel, 3), "contact_ms": hold_ticks,
            "ok": int(travel >= .08 and hold_ticks >= 640)}, states


if __name__ == "__main__":
    for err in (0, 2, 5, 8, 10, 12, 14, 16, 18, 22, 26, 32, 42, 54, 90):
        print(err, rollout(.0, err/1000.)[0])
