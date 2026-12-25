"""Runs in the editor and returns at once. ARGS: folder, size, temporal samples, spatial samples, aa (tsr|none), then START END, or 'stills' and a list of frames.
Frames land in Intermediate/film/FOLDER, in place of older ones; done.txt appears there at the end."""

import builtins
import os
import unreal

out, size, ts, ss, aa = ARGS[0], int(ARGS[1]), int(ARGS[2]), int(ARGS[3]), ARGS[4]
d = PROJECT + f"Intermediate/film/{out}"
os.makedirs(d, exist_ok=True)
for old in os.listdir(d):  # a shorter take must not keep the end of a longer one
    if old == "done.txt" or old.endswith(".png"):
        os.remove(d + "/" + old)
rng = [(int(f), int(f) + 1) for f in ARGS[6:]] if ARGS[5] == "stills" else [(int(ARGS[5]), int(ARGS[6]))]
sub = unreal.get_editor_subsystem(unreal.MoviePipelineQueueSubsystem)
Q = sub.get_queue()
Q.delete_all_jobs()
for a, b in rng:
    j = Q.allocate_new_job(unreal.MoviePipelineExecutorJob)
    j.map = unreal.SoftObjectPath("/Game/World/World.World")
    j.sequence = unreal.SoftObjectPath("/Game/World/Film/Walk.Walk")
    C = j.get_configuration()
    add = C.find_or_add_setting_by_class
    o = add(unreal.MoviePipelineOutputSetting)
    o.output_resolution = unreal.IntPoint(size, size)
    o.output_directory = unreal.DirectoryPath(d)
    o.file_name_format = "{frame_number}"
    o.use_custom_playback_range = True
    o.custom_start_frame = a
    o.custom_end_frame = b
    o.zero_pad_frame_numbers = 5
    o.override_existing_output = True
    add(unreal.MoviePipelineDeferredPassBase)
    add(unreal.MoviePipelineImageSequenceOutput_PNG)
    x = add(unreal.MoviePipelineAntiAliasingSetting)
    x.temporal_sample_count = ts
    x.spatial_sample_count = ss
    x.override_anti_aliasing = aa == "none"
    x.anti_aliasing_method = unreal.AntiAliasingMethod.AAM_NONE
    x.render_warm_up_count = 120
    x.engine_warm_up_count = 60
    v = add(unreal.MoviePipelineConsoleVariableSetting)
    for k, q in {
        "r.ScreenPercentage": 100,
        "r.MotionBlurQuality": 4,
        "r.Shadow.Virtual.SMRT.RayCountDirectional": 16,
        "r.Shadow.Virtual.SMRT.SamplesPerRayDirectional": 8,
        "r.Shadow.Virtual.ResolutionLodBiasDirectional": -1.5,
        "foliage.LODDistanceScale": 4,
        "r.ViewDistanceScale": 4,
    }.items():
        v.add_or_update_console_variable(k, q)


def fin(ex, ok):
    open(d + "/done.txt", "w").write(str(ok))


E = unreal.MoviePipelinePIEExecutor(sub)
E.on_executor_finished_delegate.add_callable_unique(fin)
builtins._film = (E, fin)
sub.render_queue_with_executor_instance(E)
print("started", rng)
