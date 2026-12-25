#!/usr/bin/env python3
# /// script
# dependencies = ["numpy", "pillow"]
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
import project as projects

AGENT = {"User-Agent": "recipe-for-unreal-engine/0.0 (https://github.com/cyharyanto/recipe-for-unreal-engine)"}
MAPS = (("Diffuse", "jpg"), ("nor_dx", "png"), ("Rough", "png"), ("AO", "png"))


def get(url):
    with urllib.request.urlopen(urllib.request.Request(url, headers=AGENT), timeout=180) as r:
        return r.read()


def files_of(name):
    return json.loads(get(f"https://api.polyhaven.com/files/{name}"))


def inside(folder, relative):
    path = (folder / relative).resolve()
    if folder.resolve() not in path.parents:
        raise ValueError(f"{relative} points outside {folder}")
    return path


def fetch(job):
    url, md5, path = job
    if path.exists() and hashlib.md5(path.read_bytes()).hexdigest() == md5:
        return 0
    data = get(url)
    if hashlib.md5(data).hexdigest() != md5:
        raise RuntimeError(f"The checksum of {url} is wrong.")
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(data)
    return len(data)


def blur(channel, radius):
    image = Image.fromarray(np.clip(channel, 0, 255).astype("u1"))
    return np.asarray(image.filter(ImageFilter.GaussianBlur(radius))).astype(np.float32)


def join_mask(colour_file, mask, out):
    """Colour and mask in one picture. Leaf colour is spread past the cut edge first, or the edges turn dark."""
    colour = np.asarray(Image.open(colour_file).convert("RGB")).astype(np.float32)
    if mask.mode.startswith("I"):
        mask = Image.fromarray((np.asarray(mask).astype(float) / 65535 * 255).astype("u1"))
    size = (colour.shape[1], colour.shape[0])
    alpha = np.asarray(mask.convert("L").resize(size)).astype(np.float32) / 255
    leaf = colour * alpha[..., None]
    filled, known = leaf.copy(), alpha.copy()
    for radius in (2, 6, 18, 60):
        weight = blur(alpha * 255, radius) / 255
        spread = np.stack([blur(leaf[..., i], radius) for i in range(3)], -1)
        here = (known < 0.5) & (weight > 0.012)
        filled[here] = spread[here] / weight[here][:, None]
        known[here] = 1
    solid = alpha > 0.5
    filled[solid] = colour[solid]
    filled[known < 0.5] = colour[solid].mean(0) if solid.any() else 0
    out.parent.mkdir(parents=True, exist_ok=True)
    Image.fromarray(np.dstack([np.clip(filled, 0, 255), alpha * 255]).astype("u1"), "RGBA").save(out)


def cut_outs(name, files, models, folder):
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
        data = get(entry["url"])
        if hashlib.md5(data).hexdigest() != entry["md5"]:
            raise RuntimeError(f"The checksum of {entry['url']} is wrong.")
        join_mask(colour[0], Image.open(io.BytesIO(data)), out)
        made.append(stem)
    return made


def trim(models, name, source, keep, leave_out=()):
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
        link = inside(folder, item["uri"])
        link.parent.mkdir(parents=True, exist_ok=True)
        if not link.exists():
            os.link(inside(original, item["uri"]), link)
    (folder / f"{name}.gltf").write_text(json.dumps(g))


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("world", type=pathlib.Path)
    p.add_argument("--project")
    a = p.parse_args()
    store = projects.find(a.project) / "Source_Assets"
    models = store / "models"
    rows = asset_list.read(a.world / "assets.csv")
    faults = asset_list.problems(rows)
    if faults:
        raise SystemExit("\n".join(faults))
    rows = [r for r in rows if r["source"].startswith("https://polyhaven.com/a/")]
    print(f"Fetching {len(rows)} assets. Powered by Poly Haven, https://polyhaven.com")
    with cf.ThreadPoolExecutor(8) as pool:
        listed = dict(zip([r["name"] for r in rows], pool.map(lambda r: files_of(r["name"]), rows)))
        jobs = []
        for r in rows:
            name, size, files = r["name"], r["size"], listed[r["name"]]
            if r["kind"] == "texture":
                for key, kind in MAPS:
                    if key in files:
                        e = files[key][size][kind]
                        jobs.append((e["url"], e["md5"], store / "textures" / f"{name}_{key}.{kind}"))
            else:
                e = files["gltf"][size]["gltf"]
                jobs.append((e["url"], e["md5"], models / name / f"{name}.gltf"))
                jobs += [(i["url"], i["md5"], inside(models / name, path)) for path, i in e["include"].items()]
        print(len(jobs), "files checked,", round(sum(pool.map(fetch, jobs)) / 1e6), "MB downloaded")
        plants = [r["name"] for r in rows if r["kind"] == "model"]
        for made in pool.map(lambda n: cut_outs(n, listed[n], models, store / "cutouts"), plants):
            if made:
                print("cut-outs made:", *made)
    rules = a.world / "scans.json"
    if rules.exists():
        for name, t in json.loads(rules.read_text()).get("trim", {}).items():
            if name.startswith("_"):
                continue
            trim(models, name, t["from"], t["keep"], t.get("leave_out", ()))


if __name__ == "__main__":
    main()
