"""Frame rate while standing at the four eye-level views in play mode, in the editor window. Not a packaged build."""

import asyncio
import math
import time
import unreal

unreal.load_object(None, "/Script/UnrealEd.Default__EditorPerformanceSettings").set_editor_property("bThrottleCPUWhenNotForeground", False)
eas = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
V = [
    (a.get_actor_label(), a.get_actor_location(), a.get_actor_rotation())
    for a in eas.get_all_level_actors()
    if a.get_actor_label().startswith("View_") and a.get_actor_label()[5].isdigit() and "overview" not in a.get_actor_label()
]
await call_tool("EditorToolset.EditorAppToolset.StartPIE")
try:
    w = unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_game_world()
    pc = unreal.GameplayStatics.get_player_controller(w, 0)
    p = pc.get_controlled_pawn()
    print("viewport", pc.get_viewport_size())
    for n, l, r in sorted(V):
        p.set_actor_location(unreal.Vector(l.x, l.y, l.z - 60), False, True)
        pc.set_control_rotation(r)
        await asyncio.sleep(3)
        dt = []
        h = unreal.register_slate_post_tick_callback(lambda d: dt.append(d))
        await asyncio.sleep(5)
        unreal.unregister_slate_post_tick_callback(h)
        dt.sort()
        print(
            n,
            "fps %.0f" % (len(dt) / sum(dt)),
            "slowest 1%% %.0f fps" % (1 / dt[int(len(dt) * 0.99) - 1]),
            "frames",
            len(dt),
        )
    au = [a for a in unreal.GameplayStatics.get_all_actors_of_class(w, unreal.AmbientSound)]
    print("sound playing", [a.audio_component.is_playing() for a in au])
finally:
    await call_tool("EditorToolset.EditorAppToolset.StopPIE")
