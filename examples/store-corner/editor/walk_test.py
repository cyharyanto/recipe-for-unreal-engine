"""Walks the place with real key presses in play mode. Measures speed and eye height, climbs the steps, and pushes at every boundary."""

import asyncio
import json
import math
import time
import unreal

ues = unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem)
bad = []
under = [None]


def ok(n, c, v):
    print(("pass " if c else "FAIL ") + n + "  " + str(v))
    if not c:
        bad.append(n)


await call_tool("EditorToolset.EditorAppToolset.StartPIE")
try:
    w = ues.get_game_world()
    pc = unreal.GameplayStatics.get_player_controller(w, 0)
    p = pc.get_controlled_pawn()
    cam = p.get_component_by_class(unreal.CameraComponent)

    def pos():
        l = p.get_actor_location()
        return l.x / 100, l.y / 100, l.z / 100

    def ground():
        l = p.get_actor_location()
        h = unreal.SystemLibrary.line_trace_single(
            w,
            l,
            unreal.Vector(l.x, l.y, l.z - 400),
            unreal.TraceTypeQuery.TRACE_TYPE_QUERY1,
            True,
            [p],
            unreal.DrawDebugTrace.NONE,
            True,
        )
        t = h.to_tuple() if h else None
        under[0] = t[9].get_actor_label() if t and t[9] else None
        return t[4].z if h else None

    def eye():
        g = ground()
        return None if g is None else (cam.get_world_location().z - g) / 100

    async def go(x, y, tmax=12, run=False, near=0.3):
        """Hold W and steer toward a point. Returns the path travelled."""
        path = [(time.time(), *pos())]
        t0 = time.time()
        keys = ["W"] + (["LeftShift"] if run else [])
        while time.time() - t0 < tmax:
            a = pos()
            if math.hypot(x - a[0], y - a[1]) < near:
                break
            pc.set_control_rotation(unreal.Rotator(pitch=0, yaw=math.degrees(math.atan2(y - a[1], x - a[0])), roll=0))
            await call_tool(
                "InputToolset.InputToolset.ApplyInput",
                request={
                    "entries": [{"key": {"keyName": k}, "value": {"x": 1, "y": 0, "z": 0}} for k in keys],
                    "durationSeconds": 0.3,
                },
            )
            path.append((time.time(), *pos()))
            eyes.append(eye())
            where.append((eyes[-1] or 0, [round(v, 2) for v in pos()], under[0]))
        return path

    eyes = []
    where = []
    await asyncio.sleep(0.5)
    start = pos()
    ok("starts standing at eye height", abs(eye() - 1.65) < 0.03, round(eye(), 3))
    a = await go(0, 5.5)
    d = p.get_velocity().length() / 100
    A = pos()
    V = []
    for run in (False, True):
        q0 = pos()
        r = await go(0, 8.6 if not run else 1.0, run=run, near=0.6)
        sp = [math.dist(r[i][1:], r[i + 1][1:]) / (r[i + 1][0] - r[i][0]) for i in range(1, len(r) - 1)]
        V.append(max(sp) if sp else 0)
    print("speeds seen m/s: walk %.2f run %.2f (sampled between key holds, so a little under)" % tuple(V))
    ok("Shift is faster than walking", V[1] > V[0] * 1.4, [round(v, 2) for v in V])
    for t in [(0, 8), (-1.5, 10.3), (-4.8, 10.6)]:
        await go(*t, run=True)
    ok("reaches the upper gate", math.hypot(pos()[0] + 4.8, pos()[1] - 10.6) < 0.6, [round(v, 2) for v in pos()])
    for n, seq in {
        "upper gate": [(-20, 10.6)],
        "rails at the bend": [(-1.5, 10.3), (4, 16)],
        "stone meets rails, lower": [(0, 5.8), (9, 5.8)],
        "stone meets rails, upper": [(-2.6, 10.6), (-2.6, 20)],
        "stone by the upper gate": [(-4.6, 10.6), (-4.6, 20)],
        "wall, street side": [(0, 7.5), (8, 6)],
        "neighbour": [(0, 1), (8, 0)],
        "lower gate": [(0, 0), (0, -12)],
        "picket fence": [(-1.2, -0.4), (-9, -0.4)],
    }.items():
        for t in seq[:-1]:
            await go(*t, run=True)
        await go(*seq[-1], tmax=3.5, run=True)
        x, y, z = pos()
        ok("held in by " + n, -6.2 < x < 3.0 and -1.9 < y < 13.35 and z > 0.5, [round(v, 2) for v in (x, y, z)])
    await go(0, 4.5, run=True)
    await go(-2.0, 4.5)
    g0 = pos()[2]
    await go(-3.2, 4.5, tmax=5)
    ok("climbs the steps to the deck", pos()[2] > 0.616 + 0.8, [round(v, 2) for v in pos()])
    await go(-3.0, 1.0, tmax=4)
    x, y, z = pos()
    ok("rail stops you at the low end of the deck", y > 1.2 and z > 1.3, [round(v, 2) for v in (x, y, z)])
    e = [v for v in eyes if v]
    ok(
        "eye height steady while walking",
        max(e) < 1.86 and min(e) > 1.4 and len(e) == len(eyes),
        (round(min(e), 2), round(sorted(e)[len(e) // 2], 3), round(max(e), 2)),
    )
    where.sort(key=lambda q: -q[0])
    print("highest eye readings", where[:3])
    print("lowest", where[-3:])
finally:
    await call_tool("EditorToolset.EditorAppToolset.StopPIE")
if bad:
    raise RuntimeError("walk test FAILED: " + ", ".join(bad))
print("walk test passed")
