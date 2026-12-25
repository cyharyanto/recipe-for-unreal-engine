"""ARGS: output folder name, then optional view names. Renders the fixed views through the real editor viewport at 2560x1440."""

import asyncio
import os
import unreal

out = PROJECT + "Captures/" + ARGS[0] + "/"
os.makedirs(out, exist_ok=True)
want = ARGS[1:]
unreal.SystemLibrary.execute_console_command(None, "t.MaxFPS 0")
unreal.load_object(None, "/Script/UnrealEd.Default__EditorPerformanceSettings").set_editor_property(
    "bThrottleCPUWhenNotForeground", False
)  # this session only
eas = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
cams = sorted(
    (a for a in eas.get_all_level_actors() if isinstance(a, unreal.CameraActor) and a.get_actor_label().startswith("View_")),
    key=lambda a: a.get_actor_label(),
)
for c in cams:
    n = c.get_actor_label()[5:]
    if want and n not in want:
        continue
    f = out + n + ".png"
    if os.path.exists(f):
        os.remove(f)
    unreal.get_editor_subsystem(unreal.LevelEditorSubsystem).editor_set_game_view(True)
    t = unreal.AutomationLibrary.take_high_res_screenshot(2560, 1440, f, c, delay=1.5, force_game_view=True)
    for _ in range(300):
        await asyncio.sleep(0.1)
        if t.is_task_done() and os.path.exists(f):
            break
    print(n, os.path.exists(f) and os.path.getsize(f))
