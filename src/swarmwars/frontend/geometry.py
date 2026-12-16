"""Procedural meshes as NumPy arrays (no Panda3D here; scene.py turns them into nodes).

A mesh is flat-shaded triangle soup: `Mesh(p, n, c)` with positions p (N×3), normals n (N×3) and colours c
(N×4), three rows per triangle, in Panda3D's frame (+Y forward, +Z up). Cosmetic only, so any random numbers
will do (NumPy's Generator, never the simulation's streams).
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np

F = np.float32


@dataclass
class Mesh:
    """Triangle soup: positions, normals and RGBA colours, one row per vertex."""

    p: np.ndarray
    n: np.ndarray
    c: np.ndarray

    @staticmethod
    def concat(meshes: list[Mesh]) -> Mesh:
        """Return the meshes joined into one."""
        return Mesh(
            np.concatenate([m.p for m in meshes]),
            np.concatenate([m.n for m in meshes]),
            np.concatenate([m.c for m in meshes]),
        )

    def interleaved(self) -> np.ndarray:
        """Return rows [x y z nx ny nz r g b a] as float32 (scene.py's vertex format)."""
        return np.ascontiguousarray(np.hstack([self.p, self.n, self.c]), dtype=F)


def hex_rgba(h: int, a: float = 1.0) -> np.ndarray:
    """Return 0xRRGGBB as an RGBA row in 0..1."""
    return np.array([(h >> 16 & 255) / 255, (h >> 8 & 255) / 255, (h & 255) / 255, a], dtype=F)


def triangles(verts: np.ndarray, faces: np.ndarray, color: np.ndarray) -> Mesh:
    """Return flat-shaded triangle soup for an indexed mesh (faces counter-clockwise seen from outside)."""
    tri = verts[faces].astype(F)  # (T, 3, 3)
    nrm = np.cross(tri[:, 1] - tri[:, 0], tri[:, 2] - tri[:, 0])
    nrm /= np.maximum(np.linalg.norm(nrm, axis=1, keepdims=True), 1e-12)
    p = tri.reshape(-1, 3)
    n = np.repeat(nrm, 3, axis=0)
    c = (
        np.broadcast_to(color, (len(p), 4)).astype(F)
        if color.ndim == 1
        else np.repeat(color, 3, axis=0).astype(F)
    )
    return Mesh(p, n.astype(F), np.ascontiguousarray(c))


def _midpoint(verts: list[np.ndarray], cache: dict[tuple[int, int], int], a: int, b: int) -> int:
    """Return the index of the unit-sphere vertex halfway along edge (a, b), adding it to verts if new.

    The midpoint of the chord is pushed out to the sphere (normalized); cache maps each edge, as its sorted
    vertex pair, to the vertex already made for it, so neighbouring triangles share it.
    """
    key = (a, b) if a < b else (b, a)
    if key not in cache:
        m = verts[a] + verts[b]
        verts.append(m / np.linalg.norm(m))
        cache[key] = len(verts) - 1
    return cache[key]


def _outward(verts: np.ndarray, faces: np.ndarray, center: np.ndarray | None = None) -> np.ndarray:
    """Return faces reordered so each winds counter-clockwise seen from outside (normal away from center)."""
    tri = verts[faces]
    nrm = np.cross(tri[:, 1] - tri[:, 0], tri[:, 2] - tri[:, 0])
    c = tri.mean(axis=1) - (verts.mean(axis=0) if center is None else center)
    flip = np.einsum("ij,ij->i", nrm, c) < 0
    out = faces.copy()
    out[flip] = out[flip][:, ::-1]
    return out


def icosphere(subdiv: int = 2) -> tuple[np.ndarray, np.ndarray]:
    """Return (unit vertices, faces) of an icosahedron subdivided `subdiv` times."""
    t = (1 + 5**0.5) / 2
    v = np.array(
        [
            [-1, t, 0],
            [1, t, 0],
            [-1, -t, 0],
            [1, -t, 0],
            [0, -1, t],
            [0, 1, t],
            [0, -1, -t],
            [0, 1, -t],
            [t, 0, -1],
            [t, 0, 1],
            [-t, 0, -1],
            [-t, 0, 1],
        ],
        dtype=float,
    )
    f = np.array(
        [
            [0, 11, 5],
            [0, 5, 1],
            [0, 1, 7],
            [0, 7, 10],
            [0, 10, 11],
            [1, 5, 9],
            [5, 11, 4],
            [11, 10, 2],
            [10, 7, 6],
            [7, 1, 8],
            [3, 9, 4],
            [3, 4, 2],
            [3, 2, 6],
            [3, 6, 8],
            [3, 8, 9],
            [4, 9, 5],
            [2, 4, 11],
            [6, 2, 10],
            [8, 6, 7],
            [9, 8, 1],
        ]
    )
    verts = list(v / np.linalg.norm(v, axis=1, keepdims=True))
    faces = f
    for _ in range(subdiv):
        # Each subdivision splits every triangle into four. An edge shared by two triangles gets one midpoint
        # vertex, found again through the cache (keyed by the edge's sorted vertex pair).
        cache: dict[tuple[int, int], int] = {}
        nf = []
        for a, b, c in faces:
            ab, bc, ca = (
                _midpoint(verts, cache, a, b),
                _midpoint(verts, cache, b, c),
                _midpoint(verts, cache, c, a),
            )
            nf += [[a, ab, ca], [b, bc, ab], [c, ca, bc], [ab, bc, ca]]
        faces = np.array(nf)
    vv = np.array(verts)
    return vv, _outward(vv, faces, np.zeros(3))


_ICO = icosphere(2)
_ROCK = [hex_rgba(0x6B625A), hex_rgba(0x5A5550), hex_rgba(0x7A6A5A)]


def asteroid(rng: np.random.Generator, radius: float, center: np.ndarray) -> Mesh:
    """Return a lumpy rock of about `radius` at `center`: an icosphere displaced by a few random waves."""
    v, f = _ICO
    k = rng.normal(size=(5, 3))
    k /= np.linalg.norm(k, axis=1, keepdims=True)
    freq = rng.uniform(1.5, 4.0, 5)
    phase = rng.uniform(0, 2 * np.pi, 5)
    bump = (np.cos((v @ k.T) * freq + phase) * rng.uniform(0.04, 0.11, 5)).sum(axis=1)
    stretch = rng.uniform(0.8, 1.2, 3)
    verts = v * (1 + bump)[:, None] * stretch * radius + center
    base = _ROCK[rng.integers(3)]
    shade = rng.uniform(0.85, 1.1, len(f))[:, None]
    col = np.clip(np.hstack([np.broadcast_to(base[:3], (len(f), 3)) * shade, np.ones((len(f), 1))]), 0, 1)
    return triangles(verts, f, col.astype(F))


def asteroid_field(centers: np.ndarray, radii: np.ndarray, seed: int = 7) -> Mesh:
    """Return every asteroid as one mesh (centres in Panda3D coordinates, radii in m)."""
    rng = np.random.default_rng(seed)
    return Mesh.concat([asteroid(rng, r, c) for c, r in zip(centers, radii)])


def box(center: tuple[float, float, float], size: tuple[float, float, float], color: np.ndarray) -> Mesh:
    """Return an axis-aligned box."""
    c = np.array(center, dtype=float)
    s = np.array(size, dtype=float) / 2
    v = np.array([[x, y, z] for x in (-1, 1) for y in (-1, 1) for z in (-1, 1)], dtype=float) * s + c
    f = np.array(
        [
            [0, 1, 3],
            [0, 3, 2],
            [4, 6, 7],
            [4, 7, 5],
            [0, 4, 5],
            [0, 5, 1],
            [2, 3, 7],
            [2, 7, 6],
            [0, 2, 6],
            [0, 6, 4],
            [1, 5, 7],
            [1, 7, 3],
        ]
    )
    return triangles(v, _outward(v, f, c), color)


def hull(
    points: list[tuple[float, float, float]], faces: list[tuple[int, int, int]], color: np.ndarray
) -> Mesh:
    """Return a closed shape from points and faces (winding fixed to face outward from its centroid)."""
    v = np.array(points, dtype=float)
    return triangles(v, _outward(v, np.array(faces)), color)


def _dart(length: float, width: float, height: float, color: np.ndarray, y0: float = 0.0) -> Mesh:
    """Return an elongated octahedron along +Y (a fuselage)."""
    pts = [
        (0, y0 + length * 0.6, 0),
        (0, y0 - length * 0.4, 0),
        (width, y0, 0),
        (-width, y0, 0),
        (0, y0, height),
        (0, y0, -height * 0.7),
    ]
    faces = [(0, 2, 4), (0, 4, 3), (0, 3, 5), (0, 5, 2), (1, 4, 2), (1, 3, 4), (1, 5, 3), (1, 2, 5)]
    return hull(pts, faces, color)


def _wing(
    span: float, root: float, sweep: float, thick: float, color: np.ndarray, y: float = 0.0, z: float = 0.0
) -> Mesh:
    """Return a pair of thin swept wings."""
    out = []
    for side in (1, -1):
        pts = [
            (0, y + root / 2, z),
            (0, y - root / 2, z),
            (side * span, y - sweep, z),
            (side * span, y - sweep - root * 0.25, z),
        ]
        p3 = [(x, yy, zz + dz) for x, yy, zz in pts for dz in (thick / 2, -thick / 2)]
        faces = [
            (0, 2, 4),
            (2, 6, 4),
            (1, 5, 3),
            (3, 5, 7),
            (0, 1, 2),
            (1, 3, 2),
            (4, 6, 5),
            (5, 6, 7),
            (0, 4, 1),
            (1, 4, 5),
            (2, 3, 6),
            (3, 7, 6),
        ]
        out.append(hull(p3, faces, color))
    return Mesh.concat(out)


def ship(kind: str, radius: float) -> tuple[Mesh, Mesh]:
    """Return (lit body, unlit glow) for a ship kind, scaled to its collision radius."""
    r = radius
    if kind == "raider":
        body = Mesh.concat(
            [
                _dart(2.4 * r, 0.45 * r, 0.4 * r, hex_rgba(0x6A6E78)),
                _wing(1.3 * r, 0.9 * r, -0.5 * r, 0.08 * r, hex_rgba(0x9A1C1C), y=-0.1 * r),
            ]
        )
        glow = box((0, -1.0 * r, 0), (0.35 * r, 0.12 * r, 0.25 * r), hex_rgba(0xFF5533))
    elif kind == "drone":
        body = Mesh.concat(
            [
                _dart(2.0 * r, 0.4 * r, 0.35 * r, hex_rgba(0x8FA3B8)),
                _wing(1.0 * r, 0.7 * r, 0.4 * r, 0.08 * r, hex_rgba(0x8FA3B8), y=-0.2 * r),
            ]
        )
        glow = box((0, -0.85 * r, 0), (0.3 * r, 0.1 * r, 0.2 * r), hex_rgba(0x55DDFF))
    elif kind in ("locust", "target"):
        v, f = icosphere(0)
        body = triangles(v * r * 0.8, f, hex_rgba(0xFF8A2A if kind == "target" else 0x3A2020))
        glow = box(
            (0, 0.7 * r, 0),
            (0.25 * r, 0.25 * r, 0.25 * r),
            hex_rgba(0xFFAA44 if kind == "target" else 0xFF3311),
        )
    else:  # player / leader
        body = Mesh.concat(
            [
                _dart(2.4 * r, 0.42 * r, 0.38 * r, hex_rgba(0x8A96A8)),
                _wing(1.2 * r, 0.8 * r, 0.2 * r, 0.08 * r, hex_rgba(0x2A6F9A), y=-0.2 * r),
            ]
        )
        glow = box((0, -1.0 * r, 0), (0.35 * r, 0.12 * r, 0.25 * r), hex_rgba(0x66CCFF))
    return body, glow


def torus(ring_r: float, tube_r: float, color: np.ndarray, nu: int = 48, nv: int = 8) -> Mesh:
    """Return a ring of radius ring_r and tube radius tube_r in the XZ plane.

    Its axis is +Y: a gate faced along Y.
    """
    u = np.linspace(0, 2 * np.pi, nu, endpoint=False)
    w = np.linspace(0, 2 * np.pi, nv, endpoint=False)
    uu, ww = np.meshgrid(u, w, indexing="ij")
    x = (ring_r + tube_r * np.cos(ww)) * np.cos(uu)
    z = (ring_r + tube_r * np.cos(ww)) * np.sin(uu)
    y = tube_r * np.sin(ww)
    verts = np.stack([x, y, z], axis=-1).reshape(-1, 3)
    idx = np.arange(nu * nv).reshape(nu, nv)
    a, b = idx, np.roll(idx, -1, axis=0)
    c, d = np.roll(idx, -1, axis=1), np.roll(np.roll(idx, -1, axis=0), -1, axis=1)
    faces = np.concatenate([np.stack([a, b, d], -1).reshape(-1, 3), np.stack([a, d, c], -1).reshape(-1, 3)])
    tri = verts[faces]
    centre_ring = np.stack(
        [
            np.cos(np.arctan2(tri[..., 2].mean(1), tri[..., 0].mean(1))) * ring_r,
            np.zeros(len(faces)),
            np.sin(np.arctan2(tri[..., 2].mean(1), tri[..., 0].mean(1))) * ring_r,
        ],
        -1,
    )
    nrm = np.cross(tri[:, 1] - tri[:, 0], tri[:, 2] - tri[:, 0])
    flip = np.einsum("ij,ij->i", nrm, tri.mean(1) - centre_ring) < 0
    faces[flip] = faces[flip][:, ::-1]
    return triangles(verts, faces, color)


def catmull_rom(points: list[tuple[float, float, float]], n: int) -> np.ndarray:
    """Return n + 1 points along a uniform Catmull-Rom spline through points (ends extrapolated).

    Stands in for the browser's THREE.CatmullRomCurve3 for the cockpit's canopy frame (cosmetic).
    """
    p = np.array(points, dtype=float)
    p = np.vstack([2 * p[0] - p[1], p, 2 * p[-1] - p[-2]])
    segs = len(p) - 3
    t = np.linspace(0, segs, n + 1)
    i = np.minimum(t.astype(int), segs - 1)
    u = (t - i)[:, None]
    p0, p1, p2, p3 = p[i], p[i + 1], p[i + 2], p[i + 3]
    return 0.5 * (
        2 * p1 + (p2 - p0) * u + (2 * p0 - 5 * p1 + 4 * p2 - p3) * u**2 + (3 * p1 - p0 - 3 * p2 + p3) * u**3
    )


def tube(
    points: list[tuple[float, float, float]], radius: float, color: np.ndarray, segs: int = 40, sides: int = 8
) -> Mesh:
    """Return a smooth-shaded tube of the given radius along a Catmull-Rom curve through points.

    The browser's cockpit tube() (THREE.TubeGeometry); used for the canopy frame.
    """
    c = catmull_rom(points, segs)
    t = np.gradient(c, axis=0)
    t /= np.linalg.norm(t, axis=1, keepdims=True)
    ref = np.where(np.abs(t[:, 2:3]) < 0.9, [[0.0, 0.0, 1.0]], [[1.0, 0.0, 0.0]])
    nx = np.cross(t, ref)
    nx /= np.linalg.norm(nx, axis=1, keepdims=True)
    ny = np.cross(t, nx)
    a = np.linspace(0, 2 * np.pi, sides, endpoint=False)
    nrm = np.cos(a)[None, :, None] * nx[:, None] + np.sin(a)[None, :, None] * ny[:, None]  # (rings, sides, 3)
    pos = c[:, None] + radius * nrm
    r0, s0 = np.meshgrid(np.arange(segs), np.arange(sides), indexing="ij")
    s1 = (s0 + 1) % sides
    quads = [(r0, s0), (r0, s1), (r0 + 1, s1), (r0 + 1, s0)]
    tri_idx = [quads[0], quads[1], quads[2], quads[0], quads[2], quads[3]]
    ri = np.stack([q[0] for q in tri_idx], -1).reshape(-1, 3)
    si = np.stack([q[1] for q in tri_idx], -1).reshape(-1, 3)
    tp, tn = pos[ri, si], nrm[ri, si]  # (T, 3, 3)
    face = np.cross(tp[:, 1] - tp[:, 0], tp[:, 2] - tp[:, 0])
    flip = np.einsum("ij,ij->i", face, tn.sum(1)) < 0  # wind every triangle to face outward
    tp[flip], tn[flip] = tp[flip][:, ::-1], tn[flip][:, ::-1]
    p = tp.reshape(-1, 3).astype(F)
    return Mesh(
        p, tn.reshape(-1, 3).astype(F), np.ascontiguousarray(np.broadcast_to(color, (len(p), 4)), dtype=F)
    )


def cylinder(r_top: float, r_bottom: float, height: float, color: np.ndarray, sides: int = 10) -> Mesh:
    """Return a capped cylinder (or frustum) along +Y, centred on the origin (THREE.CylinderGeometry)."""
    a = np.linspace(0, 2 * np.pi, sides, endpoint=False)
    ring = np.stack([np.cos(a), np.zeros(sides), np.sin(a)], -1)
    top = ring * [r_top, 0, r_top] + [0, height / 2, 0]
    bot = ring * [r_bottom, 0, r_bottom] + [0, -height / 2, 0]
    verts = np.vstack([top, bot, [[0, height / 2, 0], [0, -height / 2, 0]]])
    i = np.arange(sides)
    j = (i + 1) % sides
    faces = np.concatenate(
        [
            np.stack([i, j, sides + j], -1),
            np.stack([i, sides + j, sides + i], -1),
            np.stack([np.full(sides, 2 * sides), j, i], -1),
            np.stack([np.full(sides, 2 * sides + 1), sides + i, sides + j], -1),
        ]
    )
    return triangles(verts, _outward(verts, faces, np.zeros(3)), color)


def stars(n: int = 4000, radius: float = 40000, seed: int = 3) -> tuple[np.ndarray, np.ndarray]:
    """Return (positions, colours) of n stars on a sphere: mostly dim, a few bright, slightly tinted."""
    rng = np.random.default_rng(seed)
    d = rng.normal(size=(n, 3))
    d /= np.linalg.norm(d, axis=1, keepdims=True)
    b = np.clip(rng.pareto(3.0, n) * 0.25 + 0.15, 0, 1)
    tint = rng.uniform(-0.12, 0.12, (n, 1)) * np.array([[1.0, 0.0, -1.0]])
    col = np.clip(np.hstack([b[:, None] * (1 + tint), np.ones((n, 1))]), 0, 1)
    return (d * radius).astype(F), col.astype(F)
