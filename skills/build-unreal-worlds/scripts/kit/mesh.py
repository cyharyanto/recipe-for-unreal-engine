"""Mesh building blocks. Authored in metres on the Unreal axes (x north, y east, z up) as if right-handed;
write swaps y/z and flips winding, so Unreal receives the same numbers without mirroring."""

import contextlib
import json
import os
import pathlib
import struct

import numpy as np
import shapely.geometry
import trimesh

from project import Project

WORLD_DIR = pathlib.Path(os.environ["WORLD_DIR"])  # the facts: world.json and dimensions.json
PROJECT = Project(pathlib.Path(os.environ["WORLD_PROJECT"]))  # what is generated from them goes here
OUT = PROJECT.generated_shapes
WORLD = json.loads((WORLD_DIR / "world.json").read_text(encoding="utf-8"))
_dimensions = json.loads((WORLD_DIR / "dimensions.json").read_text(encoding="utf-8"))

FLOAT, BYTE, INDEX = 5126, 5121, 5125  # glTF's numbers for the types of what is stored
VERTICES, TRIANGLES = 34962, 34963  # and for what a stored block is used for


def D(name):
    """The one place millimetres become metres (percent and degrees pass through)."""
    value = _dimensions[name]["v"]
    return value if name.endswith(("_pct", "_deg")) else value / 1000.0


class Mesh:
    def __init__(self, name, piece=None):
        self.name, self.parts = name, {}
        self.pieces, self._piece = {}, piece

    @contextlib.contextmanager
    def piece(self, name):
        """Everything built inside this block is one named piece, so that a check can ask what it touches."""
        before, self._piece = self._piece, name
        yield
        self._piece = before

    def tris(self, mat, v, f, uv=None, col=None, nrm=None):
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
        self.parts.setdefault(mat, []).append((p, n, u, np.asarray(c, float), f))
        self.pieces.setdefault(self._piece or f"rest of {self.name}", []).append((p, f))

    def stand_in(self, name, v, f):
        """A thing that is placed by other means, such as a scanned bush. The checks see it, and it is not drawn."""
        self.pieces.setdefault(name, []).append((np.asarray(v, float), np.asarray(f, int)))

    def solid(self, mat, shape, **look):
        """Any solid that trimesh made."""
        self.tris(mat, shape.vertices, shape.faces, **look)

    def box(self, mat, x, y, z, **look):
        self.solid(mat, box_solid(x, y, z), **look)

    def slab(self, mat, outline, axis, a, b, holes=(), **look):
        """Extrude a 2D outline between a and b along an axis. Outline is (y,z) for x, (x,z) for y, (x,y) for z."""
        plan = shapely.geometry.Polygon(outline, list(holes)).buffer(0)
        shape = trimesh.creation.extrude_polygon(plan, abs(b - a))
        v, f, lo = shape.vertices.copy(), shape.faces, min(a, b)
        if axis == "x":
            v = np.c_[v[:, 2] + lo, v[:, 0], v[:, 1]]
        elif axis == "y":
            v, f = np.c_[v[:, 0], v[:, 2] + lo, v[:, 1]], f[:, ::-1]
        else:
            v = v + [0, 0, lo]
        self.tris(mat, v, f, **look)

    def arrays(self):
        """For each material: its name, places, normals, texture places, colours and triangles, each as one array."""
        for mat, parts in self.parts.items():
            starts = np.cumsum([0] + [len(p[0]) for p in parts])
            yield mat, *(np.concatenate([p[i] for p in parts]) for i in range(4)), np.concatenate([p[4] + o for p, o in zip(parts, starts)])

    def bounds(self):
        places = np.concatenate([p[0] for parts in self.parts.values() for p in parts])
        return places.min(0), places.max(0)

    def write(self):
        """Writes NAME.glb for Unreal and NAME.pieces.npz for the checks. Returns its line for the manifest."""
        OUT.mkdir(parents=True, exist_ok=True)
        (OUT / f"{self.name}.glb").write_bytes(self._as_glb())
        if self.pieces:
            shapes = {}
            for i, (name, tris) in enumerate(self.pieces.items()):
                shapes[f"{i}|{name}"] = np.concatenate([p[f] for p, f in tris]).astype("<f4")  # [triangles, 3 corners, xyz]
            np.savez(OUT / f"{self.name}.pieces.npz", **shapes)
        lo, hi = self.bounds()
        count = sum(len(p[4]) for parts in self.parts.values() for p in parts)
        return dict(name=self.name, tris=count, min=lo.round(3).tolist(), max=hi.round(3).tolist(), mats=list(self.parts))

    def _as_glb(self):
        data, views, accessors, primitives = bytearray(), [], [], []

        def store(a, component, kind, use, **more):
            data.extend(b"\0" * (-len(data) % 4))
            views.append(dict(buffer=0, byteOffset=len(data), byteLength=a.nbytes, target=use))
            data.extend(a.tobytes())
            accessors.append(dict(bufferView=len(views) - 1, componentType=component, count=len(a), type=kind, **more))
            return len(accessors) - 1

        swap = [0, 2, 1]
        for i, (_, p, n, u, c, f) in enumerate(self.arrays()):
            p = p[:, swap].astype("<f4")
            attributes = dict(
                POSITION=store(p, FLOAT, "VEC3", VERTICES, min=p.min(0).tolist(), max=p.max(0).tolist()),
                NORMAL=store(n[:, swap].astype("<f4"), FLOAT, "VEC3", VERTICES),
                TEXCOORD_0=store(u.astype("<f4"), FLOAT, "VEC2", VERTICES),
                COLOR_0=store((np.clip(c, 0, 1) * 255).round().astype("u1"), BYTE, "VEC4", VERTICES, normalized=True),
            )
            triangles = store(f[:, ::-1].astype("<u4").reshape(-1), INDEX, "SCALAR", TRIANGLES)
            primitives.append(dict(attributes=attributes, indices=triangles, material=i))
        data.extend(b"\0" * (-len(data) % 4))
        head = json.dumps(
            dict(
                asset=dict(version="2.0"),
                scene=0,
                scenes=[dict(nodes=[0])],
                nodes=[dict(mesh=0, name=self.name)],
                meshes=[dict(name=self.name, primitives=primitives)],
                materials=[dict(name=mat) for mat in self.parts],
                buffers=[dict(byteLength=len(data))],
                bufferViews=views,
                accessors=accessors,
            )
        ).encode()
        head += b" " * (-len(head) % 4)
        return (
            struct.pack("<III", 0x46546C67, 2, 28 + len(head) + len(data))
            + struct.pack("<II", len(head), 0x4E4F534A)
            + head
            + struct.pack("<II", len(data), 0x004E4942)
            + bytes(data)
        )


def write_manifest(part, *meshes):
    """Writes the meshes, and the list from which the editor imports them."""
    entries = [mesh.write() for mesh in meshes]
    (OUT / f"manifest_{part}.json").write_text(json.dumps(entries), encoding="utf-8")
    for entry in entries:
        print(entry["name"], entry["tris"], entry["min"], entry["max"], entry["mats"])


def rect(a0, a1, b0, b1):
    return [(a0, b0), (a1, b0), (a1, b1), (a0, b1)]


def box_solid(x, y, z):
    """A box from its extent along each axis, given in either order."""
    return trimesh.creation.box(bounds=[[min(x), min(y), min(z)], [max(x), max(y), max(z)]])


def grid_faces(rows, columns):
    """The triangles of a net of points that are counted row by row."""
    i, j = np.meshgrid(range(rows - 1), range(columns - 1), indexing="ij")
    p = (i * columns + j).ravel()
    return np.r_[np.c_[p, p + columns, p + columns + 1], np.c_[p, p + columns + 1, p + 1]]


def sleeve_faces(rings, around, closed=True):
    """The triangles between rings of points that follow each other. closed: the last point of a ring meets its first."""
    i, j = np.meshgrid(range(rings - 1), range(around if closed else around - 1), indexing="ij")
    p, q = (i * around + j).ravel(), (i * around + (j + 1) % around).ravel()
    return np.r_[np.c_[p, q, q + around], np.c_[p, q + around, p + around]]


def face_outward(f, n, outward):
    """Triangles and normals, both turned round when most of the normals look away from `outward`."""
    return (f[:, ::-1], -n) if (n * outward).sum(1).mean() < 0 else (f, n)


def ribbon(line, prof, ground):
    """A solid from (offset, height above the ground) outlines, one per point, along a plan line."""
    t = np.gradient(line, axis=0)
    t /= np.linalg.norm(t, axis=1, keepdims=True)
    n = np.c_[-t[:, 1], t[:, 0]]
    k = len(prof[0])
    z0 = ground(line[:, 0], line[:, 1])
    V = np.array([[(*(line[i] + n[i] * o), z0[i] + h) for o, h in prof[i]] for i in range(len(line))]).reshape(-1, 3)
    F = []
    for i in range(len(line) - 1):
        for j in range(k):
            a, b = i * k + j, i * k + (j + 1) % k
            F += [(a, b, b + k), (a, b + k, a + k)]
    e = (len(line) - 1) * k
    F += [(0, j + 1, j) for j in range(1, k - 1)] + [(e, e + j, e + j + 1) for j in range(1, k - 1)]
    T = trimesh.Trimesh(V, F, process=False)
    if T.volume < 0:
        T.invert()
    return T


def height_net(xs, ys, height):
    """The points and triangles of a surface that has one height at each place."""
    X, Y = np.meshgrid(xs, ys, indexing="ij")
    return np.c_[X.ravel(), Y.ravel(), height(X, Y).ravel()], grid_faces(len(xs), len(ys))
