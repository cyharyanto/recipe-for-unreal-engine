# Setting up

Commands run in WSL. Unreal runs on Windows, so the project has to lie on a Windows drive such as `/mnt/e/`.

```sh
S=skills/build-unreal-worlds/scripts
python3 $S/new_project.py /mnt/e/MyWorld --port 8010     # once
export WORLD_PROJECT=/mnt/e/MyWorld
python3 $S/ue.py launch
python3 $S/ue.py wait
python3 $S/ue.py exec 'import unreal; print(unreal.SystemLibrary.get_engine_version())'
```

The first start compiles shaders and can take several minutes.

## What to know

- **Two editors live side by side** when each has its own control port. 8000 is Unreal's default, so leave it to the person. `ue.py` asks the editor for its project name and runs nothing in another one.
- **The control port listens on this computer only** and has no password. Keep it that way.
- **WSL's 127.0.0.1 is usually another machine's.** `ue.py` therefore goes through Windows' own `curl.exe`. If a direct request from WSL fails, the server may still be fine.
- **Caches** go into the project's `DerivedDataCache`, set in its `DefaultEngine.ini`. Expect about 13 GB in all for a small corner.
- **Scripts in the editor** receive `PROJECT`, `WORLD` and `ARGS`, and may use `await`. What they print comes back to you.
- **Long imports** keep the editor busy. Wait for the reply; a second request meanwhile is refused or delayed.
- **A pop-up window in the editor blocks every tool.** `ue.py` reports it. Ask the person to answer it, or, in the project's own editor, find its cause in `Saved/Logs`.
- **`ue.py quit`** saves everything before it closes the editor.
- **Epic's files belong to Epic.** `new_project.py` copies the first-person template from the installed engine into the project. It stays there and out of any repository.
