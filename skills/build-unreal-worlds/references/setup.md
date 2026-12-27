# Setting up

Commands run in WSL. Unreal runs on Windows, so the project has to lie on a Windows drive such as `/mnt/e/`.

```sh
S=skills/build-unreal-worlds/scripts
python3 $S/doctor.py                                     # is everything here that a world needs?
python3 $S/new_project.py /mnt/e/MyWorld --port 8010     # once
export WORLD_PROJECT=/mnt/e/MyWorld
python3 $S/ue.py world path/to/world                     # once: the folder with world.json
python3 $S/ue.py launch
python3 $S/ue.py wait
python3 $S/ue.py exec 'import unreal; print(unreal.SystemLibrary.get_engine_version())'
```

The first start compiles shaders and can take several minutes.

## What it takes

`doctor.py` holds the list and checks it. In short:

| What | Why | Where from |
|---|---|---|
| Unreal Engine 5.8 or newer, with Templates and Feature Packs | the engine, its control server, the walking person | Epic Games Launcher |
| six of its plugins | control, Python, geometry, film; `new_project.py` turns them on | part of the engine |
| WSL2 with Python 3.10 or newer | the tools run there | Windows |
| `powershell.exe`, `curl.exe`, `wslpath` | reaching Windows from WSL | part of Windows and WSL |
| uv | fetches numpy, scipy, pillow, trimesh, shapely, mapbox_earcut and ffmpeg when a tool needs them | [astral.sh](https://docs.astral.sh/uv/) |
| a graphics card with ray tracing, of any maker; 8 GB or more advised | global illumination and film | |
| 20 GB on a Windows drive (NTFS or ReFS), and the internet for the first build | the project, and the scans | |

To change the recipe itself, `doctor.py --contribute` also looks for git, gh, Node, ruff and the two format validators.

## Where work is kept

What should hold: after a restart at any moment, nothing is lost that took time to make, and the next session finds it without asking.

- **Work lies on the disk, with the world that it belongs to.** Scripts, notes, sources and downloads for research too. `/tmp` may live in memory and be empty after a restart, and the scratch folder that an assistant's program offers often lies there.
- **A helper's task names the place for its files,** in the world's folder. Its program may tell it to use the scratch folder, and it follows that when nobody says otherwise. When it is done, look whether its files are there.
- **What must not be published stays out of the commits.** Photographs of other people that serve as reference are kept on this computer, and left out of git.
- **Work on a branch belongs in a commit** before the next long job starts.
- **What Unreal has made counts as made when its files are on the disk.** New assets can live in the editor's memory only, where everything looks finished until the editor closes. Save after each step that makes assets, then look into `Content` for the files.

## When something crashes

A render can fill the graphics card, and a card that stops answering can take Windows with it. `film.py` therefore records every render and every close view: memory, load, temperature and power, about every second and a half, each on the disk before the next.

```sh
python3 $S/monitor.py report    # the peaks, how it ended, and the last seconds before a crash
python3 $S/monitor.py           # record something else, until Ctrl+C
```

- **After a crash, read the report first.** A recording with no end shows the last readings. Compare its time with Windows' System log: the card's driver writes there (`nvlddmkm` is NVIDIA's, `amdkmdag` AMD's), and `BugCheck` or `WER-SystemErrorReporting` holds the stop code. Unreal's last words are in the project's `Saved/Logs`: after `GPU timeout` it lists the passes of the frame, and the first one that is `Active` and not `Finished` is where the card hung.
- **Let the readings overrule the guess.** A stop code that said "insufficient resources" looked like a full card. The trace of the next crash showed half of the memory free.
- **`Evicted` in `RayTracingGeometry.cpp`** means that the memory for ray tracing shapes was full, and that Unreal wanted to draw one that it had just thrown out. A crowd of dressed people does that. *For example: `r.RayTracing.ResidentGeometryMemoryPoolSizeInMB=2000` in the project's `DefaultEngine.ini`, under `[/Script/Engine.RendererSettings]`, on a card with room for it.*
- **Restart the project's editor in time.** One that works for many hours collects what it no longer needs. The signs: a step that takes longer each time, or the warning about memory that `ue.py` gives after any script. `ue.py quit` saves first. Do it before every long render. In one city street a step of 256 seconds took 27 after a restart.
- **Record your own long jobs too.** `film.py` records itself. For a renderer or a build that you wrote, run `monitor.py` beside it.
- **Leave room on the card.** Cards differ, so measure yours: make one still, and `monitor.py report` tells what it took. More pixels take more memory. The monitor warns at 92 per cent. Then close other editors, or render smaller.
- **Go up in steps.** Finish the film at a size your card holds easily before you try a larger one, so that there is always a whole film.
- **Compare the level before and after a restart.** Some things hold in the open editor, are saved without a word, and are different when the project is opened again. `restart_check.py before`, then a restart, then `restart_check.py after` names them. Do it before a long render, and whenever things are placed in a new way.
- **A crash while the editor closes is another matter.** In 5.9 it twice stopped with `NumberOfLoadsInFlight` in `AudioStreamingCache.cpp`, right after a render had finished and everything was saved. Nothing was lost. Close the crash window without a restart: a restart opens the project a second time, and that second editor uses the card and the same files.
- **An editor that starts after a crash may be silent for minutes.** One took three. Look at whether its log goes on before you stop it.

## What to know

- **Two editors live side by side** when each has its own control port. 8000 is Unreal's default, so leave it to the person. `ue.py` compares the whole path of the project file, and runs nothing in another project, even one with the same name.
- **The control port listens on this computer only** and has no password. Keep it that way.
- **WSL's 127.0.0.1 is usually another machine's.** `ue.py` therefore goes through Windows' own `curl.exe`. If a direct request from WSL fails, the server may still be fine.
- **Caches** go into the project's `DerivedDataCache`, set in its `DefaultEngine.ini`. Expect about 13 GB in all for a small corner.
- **Scripts in the editor** receive `PROJECT`, `WORLD` and `ARGS`, and may use `await`. What they print comes back to you. `import in_editor` brings what many of them need: finding an actor, the height of the ground, a picture from a camera, importing a file, a node in a material.
- **The editor's own tools** are listed by `ue.py tools`, and `ue.py tools TOOLSET` says what each one takes. `ue.py tool NAME '{json}'` calls one, with the same check for play as a script.
- **Long imports** keep the editor busy. Wait for the reply; a second request meanwhile is refused or delayed.
- **A pop-up window in the editor blocks every tool.** `ue.py` reports it. Ask the person to answer it, or, in the project's own editor, find its cause in `Saved/Logs`.
- **`ue.py quit`** saves everything before it closes the editor.
- **Epic's files belong to Epic.** `new_project.py` copies the first-person template from the installed engine into the project. It stays there and out of any repository.
