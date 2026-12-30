"""Tidy a scanned room with Open3D (MIT), if it is installed: drop strays, thin out, and work out normals.

The scan is complete without this. It helps before a mesh goes into Blender or a game engine.
"""

from __future__ import annotations

import importlib
from typing import Any

from ..structured_light_live import Mesh


def _library() -> Any:
    try:
        return importlib.import_module("open3d")
    except ImportError:
        raise RuntimeError("this needs Open3D: pip install -r mapping/requirements-scan.txt") from None


def tidy(mesh: Mesh, cell: float = 0.01, triangles: int | None = None) -> Mesh:
    """Points nearer together than ``cell`` metres become one; loose scraps go; then at most ``triangles``."""
    o3d = _library()
    m = o3d.geometry.TriangleMesh(o3d.utility.Vector3dVector(mesh.vertices), o3d.utility.Vector3iVector(mesh.triangles))
    if mesh.colours:
        m.vertex_colors = o3d.utility.Vector3dVector([[c / 255.0 for c in rgb] for rgb in mesh.colours])
    m = m.simplify_vertex_clustering(cell)
    of_piece, sizes, _ = m.cluster_connected_triangles()
    m.remove_triangles_by_mask([sizes[p] < 20 for p in of_piece])
    if triangles and len(m.triangles) > triangles:
        m = m.simplify_quadric_decimation(triangles)
    m.remove_unreferenced_vertices()
    return Mesh([(float(x), float(y), float(z)) for x, y, z in m.vertices],
                [(int(a), int(b), int(c)) for a, b, c in m.triangles],
                [(round(255 * r), round(255 * g), round(255 * b)) for r, g, b in m.vertex_colors])
