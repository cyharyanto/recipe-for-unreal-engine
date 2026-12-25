"""Frames per second while a visitor stands at each eye-level view, in play mode in the editor window. Not a packaged build."""

import asyncio
import unreal
import in_editor

STANDS = 5  # seconds that are measured at each view, after 3 to settle


async def frame_times(seconds):
    """How long each frame took, in seconds, from the shortest to the longest."""
    times = []
    listener = unreal.register_slate_post_tick_callback(times.append)
    await asyncio.sleep(seconds)
    unreal.unregister_slate_post_tick_callback(listener)
    return sorted(times)


in_editor.keep_speed_in_background()
# Eye-level views start with a number in world.json, and close-ups with a letter. An overview hangs in the air.
stands = {
    name: (camera.get_actor_location(), camera.get_actor_rotation())
    for name, camera in in_editor.view_cameras().items()
    if name[0].isdigit() and "overview" not in name
}
await call_tool("EditorToolset.EditorAppToolset.StartPIE")
try:
    game = unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_game_world()
    player = unreal.GameplayStatics.get_player_controller(game, 0)
    print("viewport", player.get_viewport_size())
    for name, (place, direction) in stands.items():
        player.get_controlled_pawn().set_actor_location(unreal.Vector(place.x, place.y, place.z - 60), False, True)
        player.set_control_rotation(direction)
        await asyncio.sleep(3)
        times = await frame_times(STANDS)
        slowest = times[int(len(times) * 0.99) - 1]
        print(f"{name} fps {len(times) / sum(times):.0f}, slowest 1% {1 / slowest:.0f} fps, frames {len(times)}")
    sounds = unreal.GameplayStatics.get_all_actors_of_class(game, unreal.AmbientSound)
    print("sound playing", [sound.audio_component.is_playing() for sound in sounds])
finally:
    await call_tool("EditorToolset.EditorAppToolset.StopPIE")
