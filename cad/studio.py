"""What the Blender pictures share: meshes written by plain Python, materials and lights set up inside Blender.

The scripts that use this file run twice. ``python3 cad/render_*.py`` writes the staff's parts
as STL files and starts Blender without a window; Blender runs the same script again to draw.
Everything that touches ``bpy`` is therefore inside a function.
"""

from __future__ import annotations

import math
import os
import shutil
import subprocess
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
MAC = "/Applications/Blender.app/Contents/MacOS/Blender"


# --- plain Python ----------------------------------------------------------------------------------

def blender() -> str:
    """The Blender program, or a clear reason to stop."""
    found = os.environ.get("BLENDER") or shutil.which("blender") or (MAC if Path(MAC).exists() else "")
    if not found:
        raise SystemExit("Blender was not found. Install it, or set BLENDER to its path.")
    return found


def _write(job) -> str:
    from cad import pictures
    from cad.kernel import box, write_stl

    path, item, trim, option, notch = job
    if notch:
        from cad import assembly as asm

        body = asm.place(item, None, option) & box(*trim) if trim else asm.place(item, None, option)
        mesh = (body - box(*notch)).mesh()
    else:
        mesh = pictures.piece((item, trim, option))
    if mesh:
        write_stl(path, mesh, item)
    return str(path)


def export(folder: Path, jobs: dict[str, tuple]) -> None:
    """Write ``name.stl`` for each ``name -> (item, trim, option, notch)``, in the staff's own place, in mm."""
    folder.mkdir(parents=True, exist_ok=True)
    with ProcessPoolExecutor(max_workers=min(12, os.cpu_count() or 1)) as pool:
        list(pool.map(_write, [(folder / f"{name}.stl", *job) for name, job in jobs.items()]))


def start(script: str, *args: str, log: Path | None = None) -> subprocess.Popen:
    """Run ``script`` inside Blender. Its arguments come after ``--``."""
    command = [blender(), "--background", "--factory-startup", "--python-exit-code", "1", "--python", script, "--",
               *args]
    out = log.open("w") if log else None
    return subprocess.Popen(command, stdout=out, stderr=subprocess.STDOUT if out else None)


def arguments() -> list[str]:
    """What follows ``--`` when Blender runs a script."""
    return sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else sys.argv[1:]


# --- inside Blender ----------------------------------------------------------------------------------

def fresh():
    """An empty scene."""
    import bpy

    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    scene.world = bpy.data.worlds.new("world")
    scene.view_settings.view_transform = "AgX"
    return scene


def sky(scene, colour, strength: float) -> None:
    scene.world.use_nodes = True
    node = scene.world.node_tree.nodes["Background"]
    node.inputs["Color"].default_value = (*colour, 1.0)
    node.inputs["Strength"].default_value = strength


def paint(name: str, colour, rough: float = 0.5, metal: float = 0.0, coat: float = 0.0, glow: float = 0.0):
    """A plain material."""
    import bpy

    made = bpy.data.materials.new(name)
    made.use_nodes = True
    node = made.node_tree.nodes["Principled BSDF"]
    node.inputs["Base Color"].default_value = (*colour, 1.0)
    node.inputs["Roughness"].default_value = rough
    node.inputs["Metallic"].default_value = metal
    node.inputs["Coat Weight"].default_value = coat
    node.inputs["Coat Roughness"].default_value = 0.08
    if glow:
        node.inputs["Emission Color"].default_value = (*colour, 1.0)
        node.inputs["Emission Strength"].default_value = glow
    return made


def carbon(name: str = "carbon", tow: float = 0.0022, radius: float = 0.0254):
    """Clear-coated twill weave, worked out from each point's angle and height on the tube."""
    made = paint(name, (0.02, 0.021, 0.023), 0.42, 0.0, 1.0)
    tree = made.node_tree
    new, link = tree.nodes.new, tree.links.new

    def math_(kind, a, b=None):
        node = new("ShaderNodeMath")
        node.operation = kind
        for n, v in enumerate((a, b)):
            if v is None:
                continue
            if isinstance(v, (int, float)):
                node.inputs[n].default_value = v
            else:
                link(v, node.inputs[n])
        return node.outputs[0]

    place = new("ShaderNodeTexCoord")
    split = new("ShaderNodeSeparateXYZ")
    link(place.outputs["Object"], split.inputs[0])
    x, y, z = split.outputs
    columns = round(2 * math.pi * radius / tow / 4) * 4  # a whole number of repeats round the tube
    around = math_("FLOOR", math_("MULTIPLY", math_("ADD", math_("ARCTAN2", y, x), math.pi),
                                  columns / (2 * math.pi)))
    up = math_("FLOOR", math_("DIVIDE", z, tow))
    over = math_("LESS_THAN", math_("FLOORED_MODULO", math_("ADD", around, up), 4.0), 1.5)
    shade = new("ShaderNodeMix")
    shade.data_type = "RGBA"
    link(over, shade.inputs["Factor"])
    shade.inputs["A"].default_value = (0.012, 0.0125, 0.014, 1.0)
    shade.inputs["B"].default_value = (0.045, 0.047, 0.052, 1.0)
    node = tree.nodes["Principled BSDF"]
    link(shade.outputs["Result"], node.inputs["Base Color"])
    link(math_("ADD", math_("MULTIPLY", over, 0.16), 0.30), node.inputs["Roughness"])
    return made


def load(path: Path, material, at=(0.0, 0.0, 0.0), sharp: float = 32.0):
    """One STL in metres, smooth except at real edges."""
    import bpy

    bpy.ops.wm.stl_import(filepath=str(path), global_scale=0.001)
    thing = bpy.context.selected_objects[0]
    thing.location = at
    thing.data.materials.clear()
    thing.data.materials.append(material)
    bpy.ops.object.select_all(action="DESELECT")
    thing.select_set(True)
    bpy.context.view_layer.objects.active = thing
    bpy.ops.object.shade_smooth_by_angle(angle=math.radians(sharp))
    thing.select_set(False)
    return thing


def soft_light(name: str, at, toward, size, watts: float, colour=(1.0, 1.0, 1.0)):
    """A rectangular lamp aimed at a point."""
    import bpy
    from mathutils import Vector

    lamp = bpy.data.lights.new(name, "AREA")
    lamp.shape, lamp.size, lamp.size_y = "RECTANGLE", size[0], size[1]
    lamp.energy, lamp.color = watts, colour
    thing = bpy.data.objects.new(name, lamp)
    thing.location = at
    thing.rotation_euler = (Vector(toward) - Vector(at)).to_track_quat("-Z", "Y").to_euler()
    bpy.context.collection.objects.link(thing)
    return thing


def aim(camera, at, toward) -> None:
    """Point a camera, upright."""
    from mathutils import Vector

    camera.location = at
    camera.rotation_euler = (Vector(toward) - Vector(at)).to_track_quat("-Z", "Y").to_euler()


def add_camera(scene, lens: float = 50.0):
    import bpy

    camera = bpy.data.objects.new("camera", bpy.data.cameras.new("camera"))
    camera.data.lens = lens
    scene.collection.objects.link(camera)
    scene.camera = camera
    return camera


def cycles(scene, samples: int) -> str:
    """Trace light properly, on the graphics chip if there is one. Returns what it runs on."""
    import addon_utils
    import bpy

    addon_utils.enable("cycles")
    scene.render.engine = "CYCLES"
    chosen = bpy.context.preferences.addons["cycles"].preferences
    for kind in ("METAL", "OPTIX", "CUDA", "HIP", "ONEAPI"):
        try:
            chosen.compute_device_type = kind
        except TypeError:
            continue
        chosen.get_devices()
        found = [d for d in chosen.devices if d.type == kind]
        if found:
            for d in chosen.devices:
                d.use = d.type == kind
            scene.cycles.device = "GPU"
            break
    scene.cycles.samples = samples
    scene.cycles.use_adaptive_sampling = True
    scene.cycles.use_denoising = True
    scene.cycles.denoising_use_gpu = scene.cycles.device == "GPU"
    scene.cycles.seed = 7
    return scene.cycles.device


def eevee(scene, samples: int) -> None:
    """The fast engine: good for sunlit open air, less so for a room lit by its own walls."""
    scene.render.engine = "BLENDER_EEVEE"
    scene.eevee.taa_render_samples = samples
    scene.eevee.use_raytracing = True
    scene.eevee.use_shadows = True
