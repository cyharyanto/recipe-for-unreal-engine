"""Proves global illumination is working: renders one view with it on and off. ARGS: view."""

import asyncio
import os
import unreal

SL = unreal.SystemLibrary
g = SL.get_console_variable_int_value
print(
    {
        k: g(k)
        for k in (
            "r.DynamicGlobalIlluminationMethod",
            "r.ReflectionMethod",
            "r.Lumen.HardwareRayTracing",
            "r.Lumen.DiffuseIndirect.Allow",
            "r.Shadow.Virtual.Enable",
            "sg.GlobalIlluminationQuality",
            "sg.ReflectionQuality",
            "sg.ShadowQuality",
            "r.RayTracing",
        )
    }
)
cam = next(
    a for a in unreal.get_editor_subsystem(unreal.EditorActorSubsystem).get_all_level_actors() if a.get_actor_label() == "View_" + ARGS[0]
)
os.makedirs(PROJECT + "Captures/gi", exist_ok=True)
was = g("r.Lumen.DiffuseIndirect.Allow")
try:
    for n, v in (("on", 1), ("off", 0)):
        SL.execute_console_command(None, f"r.Lumen.DiffuseIndirect.Allow {v}")
        await asyncio.sleep(2)
        f = PROJECT + f"Captures/gi/{n}.png"
        if os.path.exists(f):
            os.remove(f)
        t = unreal.AutomationLibrary.take_high_res_screenshot(1280, 720, f, cam, delay=1.0, force_game_view=True)
        for _ in range(200):
            await asyncio.sleep(0.1)
            if t.is_task_done() and os.path.exists(f):
                break
finally:
    SL.execute_console_command(None, f"r.Lumen.DiffuseIndirect.Allow {was}")
