"""Mesh building blocks. Authored in metres on the Unreal axes (x north, y east, z up) as if right-handed;
write swaps y/z and flips winding, so Unreal receives the same numbers without mirroring."""

import contextlib, json, struct, os, math
import numpy as np, trimesh, shapely.geometry as sg

WORLD_DIR = os.environ["WORLD_DIR"]  # the facts: world.json and dimensions.json
OUT = os.path.join(os.environ["WORLD_PROJECT"], "Source_Assets", "gen")  # what is generated from them
_d = json.load(open(os.path.join(WORLD_DIR, "dimensions.json")))
WORLD = json.load(open(os.path.join(WORLD_DIR, "world.json")))


def D(k):
    """The one place millimetres become metres (percent and degrees pass through)."""
    v = _d[k]["v"]
    return v if k.endswith(("_pct", "_deg")) else v / 1000.0


class Mesh:
    def __init__(s, name, piece=None):
        s.name, s.parts = name, {}
        s.pieces, s._piece = {}, piece

    @contextlib.contextmanager
    def piece(s, name):
        """Everything built inside this block is one named piece, so that a check can ask what it touches."""
        before, s._piece = s._piece, name
        yield
        s._piece = before

    def tris(s, mat, v, f, uv=None, col=None, nrm=None):
        """uv None: planar by dominant normal, in metres. nrm None: flat shading."""
        v = np.asarray(v, float)
        f = np.asarray(f, int)
        if len(f) == 0:
            return
        if nrm is None:
            p = v[f].reshape(-1, 3)
            n = np.cross(v[f[:, 1]] - v[f[:, 0]], v[f[:, 2]] - v[f[:, 0]])
            keep = np.linalg.norm(n, axis=1) > 1e-12
            n = n / np.maximum(np.linalg.norm(n, axis=1, keepdims=True), 1e-12)
            n = np.repeat(n, 3, 0)
            c = None if col is None else np.asarray(col)[f].reshape(-1, 4)
            u = None if uv is None else np.asarray(uv)[f].reshape(-1, 2)
            f = np.arange(len(p)).reshape(-1, 3)[keep]
        else:
            p, n, c, u = v, np.asarray(nrm, float), col, uv
        if u is None:
            a = np.abs(n).argmax(1)
            u = np.where(
                (a == 2)[:, None],
                p[:, [1, 0]],
                np.where((a == 0)[:, None], np.c_[p[:, 1], -p[:, 2]], np.c_[p[:, 0], -p[:, 2]]),
            )
        if c is None:
            c = np.ones((len(p), 4))
        s.parts.setdefault(mat, []).append((p, n, u, np.asarray(c, float), f))
        s.pieces.setdefault(s._piece or f"rest of {s.name}", []).append((p, f))

    def stand_in(s, name, v, f):
        """A thing that is placed by other means, such as a scanned bush. The checks see it, and it is not drawn."""
        s.pieces.setdefault(name, []).append((np.asarray(v, float), np.asarray(f, int)))

    def tm(s, mat, t, **k):
        s.tris(mat, t.vertices, t.faces, **k)

    def box(s, mat, x, y, z, **k):
        t = trimesh.creation.box(bounds=[[min(x), min(y), min(z)], [max(x), max(y), max(z)]])
        s.tm(mat, t, **k)

    def slab(s, mat, poly, axis, a, b, holes=(), **k):
        """Extrude a 2D outline between a and b along an axis. Outline is (y,z) for x, (x,z) for y, (x,y) for z."""
        P = sg.Polygon(poly, [h for h in holes])
        t = trimesh.creation.extrude_polygon(P.buffer(0), abs(b - a))
        v = t.vertices.copy()
        lo = min(a, b)
        if axis == "x":
            v = np.c_[v[:, 2] + lo, v[:, 0], v[:, 1]]
            f = t.faces
        elif axis == "y":
            v = np.c_[v[:, 0], v[:, 2] + lo, v[:, 1]]
            f = t.faces[:, ::-1]
        else:
            v = v + [0, 0, lo]
            f = t.faces
        s.tris(mat, v, f, **k)

    def arrays(s):
        for m, ps in s.parts.items():
            o = 0
            F = []
            for p in ps:
                F.append(p[4] + o)
                o += len(p[0])
            yield m, *[np.concatenate([p[i] for p in ps]) for i in range(4)], np.concatenate(F)

    def bounds(s):
        P = np.concatenate([p[0] for ps in s.parts.values() for p in ps])
        return P.min(0), P.max(0)

    def write(s):
        bin_, views, acc, prims, mats, tri = bytearray(), [], [], [], [], 0

        def add(a, comp, typ, target, mm=False):
            while len(bin_) % 4:
                bin_.append(0)
            views.append(dict(buffer=0, byteOffset=len(bin_), byteLength=a.nbytes, target=target))
            bin_.extend(a.tobytes())
            d = dict(bufferView=len(views) - 1, componentType=comp, count=len(a), type=typ)
            if mm:
                d.update(min=a.min(0).tolist(), max=a.max(0).tolist())
            if comp == 5121:
                d["normalized"] = True
            acc.append(d)
            return len(acc) - 1

        for m, p, n, u, c, f in s.arrays():
            sw = [0, 2, 1]
            tri += len(f)
            prims.append(
                dict(
                    attributes=dict(
                        POSITION=add(p[:, sw].astype("<f4"), 5126, "VEC3", 34962, True),
                        NORMAL=add(n[:, sw].astype("<f4"), 5126, "VEC3", 34962),
                        TEXCOORD_0=add(u.astype("<f4"), 5126, "VEC2", 34962),
                        COLOR_0=add((np.clip(c, 0, 1) * 255).round().astype("u1"), 5121, "VEC4", 34962),
                    ),
                    indices=add(f[:, ::-1].astype("<u4").reshape(-1), 5125, "SCALAR", 34963),
                    material=len(mats),
                )
            )
            mats.append(dict(name=m))
        while len(bin_) % 4:
            bin_.append(0)
        j = json.dumps(
            dict(
                asset=dict(version="2.0"),
                scene=0,
                scenes=[dict(nodes=[0])],
                nodes=[dict(mesh=0, name=s.name)],
                meshes=[dict(name=s.name, primitives=prims)],
                materials=mats,
                buffers=[dict(byteLength=len(bin_))],
                bufferViews=views,
                accessors=acc,
            )
        ).encode()
        j += b" " * (-len(j) % 4)
        os.makedirs(OUT, exist_ok=True)
        with open(os.path.join(OUT, s.name + ".glb"), "wb") as fh:
            fh.write(
                struct.pack("<III", 0x46546C67, 2, 28 + len(j) + len(bin_))
                + struct.pack("<II", len(j), 0x4E4F534A)
                + j
                + struct.pack("<II", len(bin_), 0x004E4942)
                + bytes(bin_)
            )
        if s.pieces:
            shapes = {}
            for i, (name, tris) in enumerate(s.pieces.items()):
                shapes[f"{i}|{name}"] = np.concatenate([p[f] for p, f in tris]).astype("<f4")  # [triangles, 3 corners, xyz]
            np.savez(os.path.join(OUT, s.name + ".pieces.npz"), **shapes)
        lo, hi = s.bounds()
        return dict(name=s.name, tris=tri, min=lo.round(3).tolist(), max=hi.round(3).tolist(), mats=list(s.parts))


def rect(a0, a1, b0, b1):
    return [(a0, b0), (a1, b0), (a1, b1), (a0, b1)]
