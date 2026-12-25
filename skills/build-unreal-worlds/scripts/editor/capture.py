"""Pictures from the fixed views, through the real editor viewport. ARGS: output folder under Captures, then view names, or none for all."""

import os
import unreal
import in_editor

folder, wanted = PROJECT + "Captures/" + ARGS[0] + "/", ARGS[1:]
os.makedirs(folder, exist_ok=True)
in_editor.keep_speed_in_background()
unreal.SystemLibrary.execute_console_command(None, "t.MaxFPS 0")  # a picture settles over many frames, so let them come fast
in_editor.level.editor_set_game_view(True)
for name, camera in in_editor.view_cameras().items():
    if not wanted or name in wanted:
        await in_editor.take_picture(folder + name + ".png", camera, 2560, 1440, delay=1.5)
        print(name)
