"""Films the camera path into numbered pictures. It returns at once; the file done.txt appears at the end and says whether it went well.

ARGS: output folder, size of the square picture, samples per frame, then frames START END, or 'stills' and a list of frames.
A file called stop.txt in the folder ends this render early. Older pictures in the folder are removed first."""

import builtins
import os
import unreal
import in_editor

folder, size, samples, *which = ARGS
SETTINGS = {
    "r.ScreenPercentage": 100,
    "r.MotionBlurQuality": 4,
    "r.Shadow.Virtual.SMRT.RayCountDirectional": 16,
    "r.Shadow.Virtual.SMRT.SamplesPerRayDirectional": 8,
    "r.Shadow.Virtual.ResolutionLodBiasDirectional": -1.5,
    "foliage.LODDistanceScale": 4,
    "r.ViewDistanceScale": 4,
}


def empty_folder():
    """A shorter take must not keep the end of a longer one."""
    os.makedirs(folder, exist_ok=True)
    for name in os.listdir(folder):
        if name in ("done.txt", "stop.txt") or name.endswith(".png"):
            os.remove(f"{folder}/{name}")


def add_job(queue, first, end):
    job = queue.allocate_new_job(unreal.MoviePipelineExecutorJob)
    job.map = unreal.SoftObjectPath(in_editor.object_path(in_editor.LEVEL))
    job.sequence = unreal.SoftObjectPath(in_editor.object_path(in_editor.FILM_SEQUENCE))
    setting = job.get_configuration().find_or_add_setting_by_class
    output = setting(unreal.MoviePipelineOutputSetting)
    output.output_resolution = unreal.IntPoint(int(size), int(size))
    output.output_directory = unreal.DirectoryPath(folder)
    output.file_name_format = "{frame_number}"
    output.zero_pad_frame_numbers = 5
    output.override_existing_output = True
    output.use_custom_playback_range = True
    output.custom_start_frame, output.custom_end_frame = first, end
    setting(unreal.MoviePipelineDeferredPassBase)
    setting(unreal.MoviePipelineImageSequenceOutput_PNG)
    smoothing = setting(unreal.MoviePipelineAntiAliasingSetting)
    smoothing.temporal_sample_count, smoothing.spatial_sample_count = int(samples), 1
    smoothing.render_warm_up_count, smoothing.engine_warm_up_count = 120, 60
    variables = setting(unreal.MoviePipelineConsoleVariableSetting)
    for name, value in SETTINGS.items():
        variables.add_or_update_console_variable(name, value)


def second_of(frame):
    rate = unreal.load_asset(in_editor.FILM_SEQUENCE).get_display_rate()
    return frame * rate.denominator / rate.numerator


def stop_when_asked(seconds):
    """Looks every two seconds. The editor calls this while it draws, because nobody can send it a script during a render."""
    waited[0] += seconds
    if waited[0] > 2:
        waited[0] = 0.0
        if os.path.exists(folder + "/stop.txt"):
            os.remove(folder + "/stop.txt")
            executor.cancel_all_jobs()


def report_end(_, went_well):
    unreal.unregister_slate_post_tick_callback(watch)
    in_editor.set_film_clock(0.0)
    with open(folder + "/done.txt", "w") as file:
        file.write(str(went_well))


empty_folder()
ranges = [(int(f), int(f) + 1) for f in which[1:]] if which[0] == "stills" else [tuple(map(int, which))]
in_editor.set_film_clock(0.0 if which[0] == "stills" else second_of(ranges[0][0]))  # what moves goes on where the section before ended
subsystem = unreal.get_editor_subsystem(unreal.MoviePipelineQueueSubsystem)
subsystem.get_queue().delete_all_jobs()
for first, end in ranges:
    add_job(subsystem.get_queue(), first, end)
executor = unreal.MoviePipelinePIEExecutor(subsystem)
executor.on_executor_finished_delegate.add_callable_unique(report_end)
builtins._running_film = (executor, report_end)  # held here, or Python lets go of both before the film is done
waited = [0.0]
watch = unreal.register_slate_post_tick_callback(stop_when_asked)
subsystem.render_queue_with_executor_instance(executor)
print("started", ranges)
