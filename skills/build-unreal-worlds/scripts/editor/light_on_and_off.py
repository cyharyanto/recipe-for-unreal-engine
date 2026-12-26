"""One view with global illumination on, and the same view with it off, for light_check.py. ARGS: view name."""

import asyncio
import os
import unreal
import in_editor

SWITCH = "r.Lumen.DiffuseIndirect.Allow"
SETTINGS = (
    "r.DynamicGlobalIlluminationMethod",
    "r.ReflectionMethod",
    "r.Lumen.HardwareRayTracing",
    SWITCH,
    "r.Shadow.Virtual.Enable",
    "sg.GlobalIlluminationQuality",
    "sg.ReflectionQuality",
    "sg.ShadowQuality",
    "r.RayTracing",
)


def switch_indirect_light(value):
    unreal.SystemLibrary.execute_console_command(None, f"{SWITCH} {value}")


cameras = in_editor.view_cameras()
if ARGS[0] not in cameras:
    raise RuntimeError(f"No view is called {ARGS[0]}. There are: {', '.join(cameras)}")
setting = unreal.SystemLibrary.get_console_variable_int_value
print({name: setting(name) for name in SETTINGS})
folder = PROJECT + "Captures/gi/"
os.makedirs(folder, exist_ok=True)
before = setting(SWITCH)
try:
    for name, value in (("on", 1), ("off", 0)):
        switch_indirect_light(value)
        await asyncio.sleep(2)
        await in_editor.take_picture(folder + name + ".png", cameras[ARGS[0]], 1280, 720)
finally:
    switch_indirect_light(before)
