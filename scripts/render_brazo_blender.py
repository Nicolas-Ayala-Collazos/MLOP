"""Build and render the MLOP robotic arm scene in Blender (tested with 4.3.2).

blender -b -t 5 --python scripts/render_brazo_blender.py -- /tmp/mlop-arm
"""
import math
import os
from pathlib import Path
import sys

import bpy
from mathutils import Vector

out = Path(sys.argv[sys.argv.index("--") + 1]).resolve()
out.mkdir(parents=True, exist_ok=True)
bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene
scene.render.engine = "BLENDER_WORKBENCH"
scene.render.resolution_x = 520
scene.render.resolution_y = 302
scene.render.resolution_percentage = 100
scene.render.image_settings.file_format = "PNG"
scene.render.fps = 12
scene.frame_start, scene.frame_end = 1, 72
scene.frame_step = 2
view = scene.display.shading
view.light = "STUDIO"
view.studiolight_rotate_z = 0.2
view.color_type = "OBJECT"
view.show_shadows = True
view.show_cavity = True
view.cavity_type = "BOTH"
view.show_specular_highlight = True

NAVY = (0.065, 0.105, 0.20, 1)
FLOOR = (0.19, 0.25, 0.35, 1)
STEEL = (0.45, 0.57, 0.70, 1)
ICE = (0.53, 0.77, 0.92, 1)
BLUE = (0.09, 0.47, 0.94, 1)
ORANGE = (0.99, 0.33, 0.13, 1)
GREEN = (0.05, 0.72, 0.42, 1)
GOLD = (0.95, 0.56, 0.15, 1)


def style(name, color, bevel=0.0):
    obj = bpy.context.object
    obj.name, obj.color = name, color
    if bevel:
        mod = obj.modifiers.new("Rounded edges", "BEVEL")
        mod.width, mod.segments = bevel, 3
        mod = obj.modifiers.new("Weighted normals", "WEIGHTED_NORMAL")
        mod.keep_sharp = True
    return obj


def box(name, loc, dims, color, bevel=0.045):
    bpy.ops.mesh.primitive_cube_add(size=1, location=loc)
    bpy.context.object.dimensions = dims
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    return style(name, color, bevel)


def cyl(name, loc, radius, depth, color, axle=False):
    bpy.ops.mesh.primitive_cylinder_add(vertices=40, radius=radius, depth=depth, location=loc)
    if axle:
        bpy.context.object.rotation_euler.x = math.pi / 2
    return style(name, color, 0.018)


box("Stage", (0, 0, -0.20), (200, 200, 0.30), FLOOR)
box("Cell platform", (0, 0, 0), (8.1, 3.5, 0.18), NAVY, 0.11)
for x in (-1.9, 2.45):
    box("Part station", (x, 0, 0.25), (1.12, 0.98, 0.35), STEEL)
    box("Station plate", (x, 0, 0.44), (0.97, 0.84, 0.07), BLUE if x < 0 else GREEN)
    for j in (-0.32, 0.32):
        box("Alignment mark", (x + j, 0, 0.48), (0.04, 0.56, 0.009), ICE, 0)
for j in range(25):
    box("Front edge hash", (-3.62+j*.3, -1.57, 0.093), (0.10, .055, .009), STEEL, 0)
cyl("Bolted base", (0, 0, 0.25), .68, 0.33, STEEL)
cyl("Rotary base", (0, 0, 0.48), .50, 0.36, NAVY)
box("Pedestal", (0, 0, .75), (.59, .62, .50), BLUE)
hub = Vector((0, 0, 1.00))
cyl("Shoulder", hub, .31, .59, NAVY, True)
cyl("Shoulder face", (0, -.31, 1.0), .20, .065, ICE, True)
upper = box("Upper link", (0, 0, 0), (0.46, .49, 2.06), BLUE, .085)
fore = box("Forearm", (0, 0, 0), (.33, .39, 2.00), BLUE, .070)
elbow = cyl("Elbow", (0, 0, 0), .28, .55, NAVY, True)
elbow_cap = cyl("Elbow face", (0, 0, 0), .19, .06, ICE, True)
wrist = box("Wrist", (0, 0, 0), (.40, .36, .30), NAVY)
jaws = [box("Parallel gripper", (0, 0, 0), (.09, .11, .34), ICE) for _ in range(2)]
part = box("Sample block", (-1.9, 0, .63), (.38, .38, .30), GOLD)
box("Sample top", (-1.9, 0, .785), (.21, .21, .011), NAVY, 0)
mark = bpy.context.object
box("Cell control panel", (3.28, .56, .74), (.70, .84, 1.28), NAVY)
beacon = cyl("Link status light", (3.28, .56, 1.44), .145, .13, BLUE)
for k in range(3):
    box("Panel stripe", (3.28, .125, .77+k*.11), (.40, .03, .034), STEEL, 0)

bpy.ops.object.camera_add(location=(5.4, -11.8, 7.5))
camera = bpy.context.object
camera.rotation_euler = (Vector((0, 0, 1.68)) - camera.location).to_track_quat("-Z", "Y").to_euler()
camera.data.type = "ORTHO"
camera.data.ortho_scale = 9.8
scene.camera = camera

# Wrist waypoints; link loss holds the exact same pose until confirmation.
points = [(1, -1.9, 1.48), (9, -1.9, .99), (13, -1.9, .99),
          (23, -.83, 2.51), (38, -.83, 2.51), (50, 1.60, 2.23),
          (59, 2.45, .99), (63, 2.45, .99), (72, 2.45, 1.82)]


def sample(f):
    for (fa, xa, za), (fb, xb, zb) in zip(points, points[1:]):
        if f <= fb:
            u = (f-fa) / (fb-fa)
            u = u*u*(3-2*u)
            return Vector((xa+(xb-xa)*u, 0, za+(zb-za)*u))
    raise ValueError(f)


def link(obj, a, b):
    obj.location = (a + b) / 2
    obj.rotation_euler = (b - a).to_track_quat("Z", "Y").to_euler()


animated = [upper, fore, elbow, elbow_cap, wrist, *jaws, part, mark]
for frame in range(1, 73):
    tip = sample(frame)
    delta = tip-hub
    L1, L2 = 2.06, 2.00
    h = (L1*L1 - L2*L2 + delta.length_squared)/(2*delta.length)
    rise = math.sqrt(max(0, L1*L1-h*h))
    v = delta.normalized()
    # Project a fixed elbow pole into the plane normal to the wrist vector.
    pole = Vector((0, .75, 1))
    perpendicular = (pole - pole.dot(v)*v).normalized()
    joint = hub + h*v + rise*perpendicular
    link(upper, hub, joint)
    link(fore, joint, tip)
    elbow.location = joint
    elbow_cap.location = joint + Vector((0,-.30,0))
    wrist.location = tip
    opening = .235 if 12 <= frame < 63 else .31
    for i, jaw in enumerate(jaws):
        jaw.location = tip + Vector((opening*(-1 if i == 0 else 1), 0, -.23))
    part.location = (Vector((-1.9, 0, .63)) if frame <= 12 else
                     tip + Vector((0, 0, -.36)) if frame < 60 else Vector((2.45, 0, .63)))
    mark.location = part.location + Vector((0,0,.156))
    for obj in animated:
        obj.keyframe_insert(data_path="location", frame=frame)
        obj.keyframe_insert(data_path="rotation_euler", frame=frame)
    for obj in (upper, fore, beacon):
        obj.color = BLUE if frame < 24 else ORANGE if frame <= 38 else GREEN
        obj.keyframe_insert(data_path="color", frame=frame)

scene.frame_set(1)
bpy.ops.wm.save_as_mainfile(filepath=str(out / "brazo-mlop.blend"))
scene.render.filepath = str(out / "brazo-")
if "MLOP_TEST_FRAME" in os.environ:
    frame = int(os.environ["MLOP_TEST_FRAME"])
    scene.frame_set(frame)
    scene.render.filepath = str(out / f"brazo-{frame:04}.png")
    bpy.ops.render.render(write_still=True)
else:
    bpy.ops.render.render(animation=True)
