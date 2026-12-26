#!/usr/bin/env python3
# /// script
# dependencies = ["numpy==2.5.5", "pillow==13.0.0"]
# ///
"""Downloads the Poly Haven assets named in a world's assets.csv into the project, and checks every file's checksum.

  uv run fetch_assets.py WORLD_FOLDER --project PROJECT_FOLDER

Powered by Poly Haven (https://polyhaven.com), whose assets are CC0. Files that are already there are kept.
Their model packages come without the cut-out masks for leaves, so this fetches those too and joins them to the colour.
"""

import argparse
import concurrent.futures as cf
import glob
import hashlib
import io
import json
import os
import pathlib
import urllib.request

import numpy as np
from PIL import Image, ImageFilter

import asset_list
from project import Project

AGENT = {"User-Agent": "recipe-for-unreal-engine/0.0"}  # Poly Haven asks for a name. It is the tool's, and tells nothing about a person.
MAPS = (("Diffuse", "jpg"), ("nor_dx", "png"), ("Rough", "png"), ("AO", "png"))


def download(url):
    with urllib.request.urlopen(urllib.request.Request(url, headers=AGENT), timeout=180) as r:
        return r.read()


def download_checked(url, md5):
    data = download(url)
    if hashlib.md5(data).hexdigest() != md5:
        raise RuntimeError(f"The checksum of {url} is wrong.")
    return data


def list_files(name):
    """What Poly Haven offers for one asset: {map: {size: {format: address and checksum}}}."""
    return json.loads(download(f"https://api.polyhaven.com/files/{name}"))


def path_inside(folder, relative):
    """The path, when it stays inside the folder. A list from the internet must not write anywhere else."""
    path = (folder / relative).resolve()
    if folder.resolve() not in path.parents:
        raise ValueError(f"{relative} points outside {folder}")
    return path


def fetch_file(job):
    """Downloads one file, unless it is there already and whole. Returns how many bytes came."""
    url, md5, path = job
    if path.exists() and hashlib.md5(path.read_bytes()).hexdigest() == md5:
        return 0
    data = download_checked(url, md5)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(data)
    return len(data)


def blur_channel(channel, radius):
    image = Image.fromarray(np.clip(channel, 0, 255).astype("u1"))
    return np.asarray(image.filter(ImageFilter.GaussianBlur(radius))).astype(np.float32)


def save_cut_out(colour_file, mask, out):
    """Colour and mask in one picture. Leaf colour is spread past the cut edge first, or the edges turn dark."""
    colour = np.asarray(Image.open(colour_file).convert("RGB")).astype(np.float32)
    if mask.mode.startswith("I"):
        mask = Image.fromarray((np.asarray(mask).astype(float) / 65535 * 255).astype("u1"))
    size = (colour.shape[1], colour.shape[0])
    alpha = np.asarray(mask.convert("L").resize(size)).astype(np.float32) / 255
    leaf = colour * alpha[..., None]
    filled, known = leaf.copy(), alpha.copy()
    for radius in (2, 6, 18, 60):
        weight = blur_channel(alpha * 255, radius) / 255
        spread = np.stack([blur_channel(leaf[..., i], radius) for i in range(3)], -1)
        here = (known < 0.5) & (weight > 0.012)
        filled[here] = spread[here] / weight[here][:, None]
        known[here] = 1
    solid = alpha > 0.5
    filled[solid] = colour[solid]
    filled[known < 0.5] = colour[solid].mean(0) if solid.any() else 0
    out.parent.mkdir(parents=True, exist_ok=True)
    Image.fromarray(np.dstack([np.clip(filled, 0, 255), alpha * 255]).astype("u1"), "RGBA").save(out)


def make_cut_outs(name, files, models, folder):
    """Makes NAME_rgba.png for each published mask of a model. Returns what it made."""
    made = []
    masks = [k for k in files if any(w in k.lower() for w in ("alpha", "opacity"))] or [k for k in files if "mask" in k.lower()]
    for key in masks:
        entry = files[key].get("2k") if isinstance(files[key], dict) else None
        if not entry:
            continue
        entry = entry.get("png") or entry.get("jpg")
        stem = os.path.basename(entry["url"]).split("_2k")[0]
        for word in ("_alpha", "_opacity", "_mask"):
            stem = stem.replace(word, "")
        colour = [f for f in glob.glob(f"{models}/{name}/textures/*diff*") if os.path.basename(f).startswith(stem + "_diff")]
        out = folder / f"{stem}_rgba.png"
        if not colour or out.exists():
            continue
        save_cut_out(colour[0], Image.open(io.BytesIO(download_checked(entry["url"], entry["md5"]))), out)
        made.append(stem)
    return made


def make_lighter_model(models, name, source, keep, leave_out=()):
    """A lighter model with only some of the source's objects, and without the surfaces in leave_out.
    Its files are hard links, so they take no extra space."""
    folder, original = models / name, models / source
    g = json.loads((original / f"{source}.gltf").read_text())
    nodes = [n for n in g["nodes"] if n.get("name") in keep]
    materials = [m["name"] for m in g["materials"]]
    if len(nodes) != len(keep) or set(leave_out) - set(materials):
        raise RuntimeError(f"{source} no longer holds {keep} or {leave_out}")
    g["meshes"] = [g["meshes"][n["mesh"]] for n in nodes]
    for mesh in g["meshes"]:
        mesh["primitives"] = [p for p in mesh["primitives"] if materials[p["material"]] not in leave_out]
    for i, n in enumerate(nodes):
        n.update(mesh=i, name=n["name"].replace(source, name))
    g.update(nodes=nodes, scenes=[{"nodes": list(range(len(nodes)))}], scene=0)
    for item in g["buffers"] + g["images"]:
        link = path_inside(folder, item["uri"])
        link.parent.mkdir(parents=True, exist_ok=True)
        if not link.exists():
            os.link(path_inside(original, item["uri"]), link)
    (folder / f"{name}.gltf").write_text(json.dumps(g))


def downloads_for(asset, files, store):
    """(address, checksum, where it goes) for every file of one line in assets.csv."""
    name, size = asset["name"], asset["size"]
    if asset["kind"] == "texture":
        maps = [(key, ending, files[key][size][ending]) for key, ending in MAPS if key in files]
        return [(e["url"], e["md5"], store / "textures" / f"{name}_{key}.{ending}") for key, ending, e in maps]
    model, folder = files["gltf"][size]["gltf"], store / "models" / name
    parts = [(e["url"], e["md5"], path_inside(folder, path)) for path, e in model["include"].items()]
    return [(model["url"], model["md5"], folder / f"{name}.gltf"), *parts]


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("world", type=pathlib.Path)
    p.add_argument("--project")
    a = p.parse_args()
    store = Project.find(a.project).source_assets
    models = store / "models"
    rows = asset_list.read_assets(a.world / "assets.csv")
    faults = asset_list.find_problems(rows)
    if faults:
        raise SystemExit("\n".join(faults))
    rows = [r for r in rows if r["source"].startswith("https://polyhaven.com/a/")]
    print(f"Fetching {len(rows)} assets. Powered by Poly Haven, https://polyhaven.com")
    with cf.ThreadPoolExecutor(8) as pool:
        listed = dict(zip([r["name"] for r in rows], pool.map(lambda r: list_files(r["name"]), rows)))
        jobs = [job for r in rows for job in downloads_for(r, listed[r["name"]], store)]
        print(len(jobs), "files checked,", round(sum(pool.map(fetch_file, jobs)) / 1e6), "MB downloaded")
        plants = [r["name"] for r in rows if r["kind"] == "model"]
        for made in pool.map(lambda n: make_cut_outs(n, listed[n], models, store / "cutouts"), plants):
            if made:
                print("cut-outs made:", *made)
    rules = a.world / "scans.json"
    if rules.exists():
        for name, t in json.loads(rules.read_text()).get("trim", {}).items():
            if name.startswith("_"):
                continue
            make_lighter_model(models, name, t["from"], t["keep"], t.get("leave_out", ()))


if __name__ == "__main__":
    main()
