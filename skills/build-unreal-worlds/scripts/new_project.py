#!/usr/bin/env python3
"""Makes an empty Unreal project that is ready for a world.

  new_project.py /mnt/e/MyWorld [--port 8010] [--engine 'C:\\...\\UE_5.9']

The walking template is copied from your own installed engine, because it belongs to Epic and is not part of this recipe.
Caches go into the project folder, so that a small system drive stays free. An existing project is left as it is.
"""

import argparse
import json
import pathlib
import re
import shutil
import subprocess

import project as projects

OLDEST = (5, 8)  # the first version with the control server
PLUGINS = [
    "PythonScriptPlugin",
    "EditorScriptingUtilities",
    "GeometryScripting",
    "MovieRenderPipeline",
    "ModelContextProtocol",
    "AllToolsets",
]
FIND_ENGINES = r"""
$k = 'HKLM:\SOFTWARE\EpicGames\Unreal Engine'
if (Test-Path $k) { Get-ChildItem $k | ForEach-Object { (Get-ItemProperty $_.PSPath).InstalledDirectory } }
$b = 'HKCU:\Software\Epic Games\Unreal Engine\Builds'
if (Test-Path $b) { (Get-ItemProperty $b).PSObject.Properties | Where-Object { $_.Name -notlike 'PS*' } | ForEach-Object { $_.Value } }
"""
ENGINE_INI = """[/Script/EngineSettings.GameMapsSettings]
EditorStartupMap=/Game/World/World
GameDefaultMap=/Game/World/World

[/Script/Engine.RendererSettings]
; global illumination and reflections by Lumen, traced by the graphics card
r.DynamicGlobalIlluminationMethod=1
r.ReflectionMethod=1
r.Lumen.HardwareRayTracing=True
r.RayTracing=True
r.SkinCache.CompileShaders=True
r.GenerateMeshDistanceFields=False
r.Shadow.Virtual.Enable=1
r.Nanite.ProjectEnabled=True
r.AntiAliasingMethod=4
r.DefaultFeature.AutoExposure.ExtendDefaultLuminanceRange=True
r.DefaultFeature.MotionBlur=False

[/Script/WindowsTargetPlatform.WindowsTargetSettings]
DefaultGraphicsRHI=DefaultGraphicsRHI_DX12
+D3D12TargetedShaderFormats=PCD3D_SM6

[DerivedDataCacheStores]
WorldLocal=(Type=FileSystem, UnusedFileAge=34, PromptIfMissing=false, Path={project}DerivedDataCache)

[DerivedDataCacheGraphs]
Default=(ProjectPak, EnginePak, WorldLocal)
Installed=(ProjectPak, InstalledProjectPak, EnginePak=InstalledEnginePak, EnterprisePak, WorldLocal)
"""


def version_of(engine):
    """(5, 9) for a folder that holds Unreal 5.9, read from the engine's own version file."""
    file = projects_path(engine) / "Engine/Build/Build.version"
    if not file.exists():
        return None
    v = json.loads(file.read_text(encoding="utf-8-sig"))
    return v["MajorVersion"], v["MinorVersion"]


def projects_path(windows_path):
    return pathlib.Path(subprocess.check_output(["wslpath", "-u", str(windows_path)], text=True).strip())


def find_engine():
    out = subprocess.run(["powershell.exe", "-NoProfile", "-Command", FIND_ENGINES], capture_output=True, text=True, cwd="/mnt/c").stdout
    found = {line.strip().replace("/", "\\").rstrip("\\") for line in out.splitlines() if line.strip()}
    usable = sorted((version_of(e), e) for e in found if version_of(e))
    if not usable:
        raise SystemExit("No installed Unreal Engine was found. Name its folder with --engine.")
    return usable[-1][1]


def copy_template(templates, folder):
    """The walking template with everything it refers to. Without the mannequin, Unreal asks about a broken Blueprint
    each time somebody presses Play, and the question blocks every tool."""
    first_person, resources, content = templates / "TP_FirstPersonBP", templates / "TemplateResources/High", folder / "Content"
    for part in ("Blueprints", "Anims"):
        shutil.copytree(first_person / "Content/FirstPerson" / part, content / "FirstPerson" / part)
    for part in ("Input", "Characters"):
        shutil.copytree(resources / part / "Content", content / part)
    (folder / "Config").mkdir()
    shutil.copy(first_person / "Config/DefaultInput.ini", folder / "Config")


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("folder", type=pathlib.Path)
    p.add_argument("--port", type=int, default=8010, help="control port; 8000 is Unreal's default and may be your own editor's")
    p.add_argument("--engine")
    a = p.parse_args()
    folder, name = a.folder.resolve(), re.sub(r"\W", "", a.folder.name)
    if not str(folder).startswith("/mnt/"):
        raise SystemExit("Unreal needs the project on a Windows drive, such as /mnt/e/MyWorld.")
    if (folder / projects.SETTINGS).exists():
        print(f"{folder} is already a project. Nothing was changed.")
        return
    if folder.exists() and any(folder.iterdir()):
        raise SystemExit(f"{folder} already holds other files. Choose an empty folder.")
    engine = a.engine or find_engine()
    version = version_of(engine)
    if not version or version < OLDEST:
        raise SystemExit(f"Unreal {OLDEST[0]}.{OLDEST[1]} or newer is needed. Found {version} in {engine}.")

    copy_template(projects_path(engine) / "Templates", folder)
    (folder / "Config/DefaultEngine.ini").write_text(ENGINE_INI.format(project=projects.for_unreal(folder)), encoding="utf-8")
    uproject = {
        "FileVersion": 3,
        "EngineAssociation": "%d.%d" % version,
        "Plugins": [{"Name": n, "Enabled": True} for n in PLUGINS],
    }
    (folder / f"{name}.uproject").write_text(json.dumps(uproject, indent=1), encoding="utf-8")
    (folder / projects.SETTINGS).write_text(json.dumps({"name": name, "port": a.port, "engine": engine}, indent=1), encoding="utf-8")
    print(f"Made {folder} for Unreal {version[0]}.{version[1]}, control port {a.port}.")


if __name__ == "__main__":
    main()
