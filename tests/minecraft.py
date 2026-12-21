import math
import os
import sys
import tempfile
from pathlib import Path

import bpy
from mathutils import Vector

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import ra1nyxinMenu as addon

addon.register()
settings = bpy.context.scene.ra1nyxin_menu
settings.section = 'MC'


def create_skin(path, width, height):
    image = bpy.data.images.new('fixture', width=width, height=height, alpha=True)
    pixels = [0.8, 0.4, 0.2, 1.0] * (width * height)
    # Transparent outside base skin is important for modern overlay.
    if height == 64:
        for y in range(32):
            for x in range(width):
                pixels[(y*width+x)*4+3] = 0.0
    image.pixels.foreach_set(pixels)
    image.filepath_raw = path
    image.file_format = 'PNG'
    image.save()
    bpy.data.images.remove(image)


def bounds_uv(obj, face_index):
    p = obj.data.polygons[face_index]
    uv = obj.data.uv_layers.active.data
    coords = [uv[i].uv for i in p.loop_indices]
    return tuple(round(f(v[i] for v in coords), 5) for i in (0,1) for f in (min,max))


with tempfile.TemporaryDirectory() as folder:
    modern = os.path.join(folder, 'modern.png')
    legacy = os.path.join(folder, 'legacy.png')
    invalid = os.path.join(folder, 'invalid.png')
    create_skin(modern, 64, 64)
    create_skin(legacy, 64, 32)
    create_skin(invalid, 32, 32)
    for arms, expected in (('WIDE', 0.25), ('SLIM', 0.1875)):
        settings.mc_arm = arms
        settings.mc_pack = True
        bpy.context.scene.cursor.location = (3, 5, 1)
        assert bpy.ops.ra1nyxin_menu.import_mc(filepath=modern) == {'FINISHED'}
        body = bpy.context.active_object
        parts = {o.name.split('.')[0]: o for o in [body, *body.children]}
        assert len(parts) == 6
        arm = parts['MC 右臂']
        assert abs((max(v.co.x for v in arm.data.vertices[:8]) - min(v.co.x for v in arm.data.vertices[:8])) - expected) < 1e-6
        assert abs(body.location.z - 1.75) < 1e-6
        assert all(len(o.data.polygons) == 12 for o in parts.values())
        assert all(o.parent == body for o in parts.values() if o != body)
        assert tuple(round(v, 4) for v in bounds_uv(parts['MC 头'], 0)) == (0.125, 0.25, 0.75, 0.875)
        assert all(abs(a-b) < 0.00001 for a,b in zip(bounds_uv(arm, 0), (44/64, (44 + (3 if arms == 'SLIM' else 4))/64, 32/64, 44/64)))
        texture = next(n for n in arm.data.materials[1].node_tree.nodes if n.bl_idname == 'ShaderNodeTexImage')
        assert texture.image.packed_file
        shader = next(n for n in arm.data.materials[1].node_tree.nodes if n.bl_idname == 'ShaderNodeBsdfPrincipled')
        assert shader.inputs['Alpha'].is_linked
        before = arm.matrix_world @ arm.data.vertices[0].co
        arm.rotation_euler.x = math.pi / 2
        bpy.context.view_layer.update()
        after = arm.matrix_world @ arm.data.vertices[0].co
        assert (before - after).length > 0.1
        # Outer-layer vertices rotate with the same selected part.
        assert arm.data.polygons[6].material_index == 1
        assert all(p.normal.length > 0.99 for p in arm.data.polygons)
        print('PASS', arms)
    settings.mc_arm = 'WIDE'
    settings.mc_pack = False
    assert bpy.ops.ra1nyxin_menu.import_mc(filepath=legacy) == {'FINISHED'}
    body = bpy.context.active_object
    parts = {o.name.split('.')[0]: o for o in [body, *body.children]}
    assert len(parts['MC 头'].data.polygons) == 12
    assert len(parts['MC 左臂'].data.polygons) == 6
    tex = next(n for n in parts['MC 头'].data.materials[0].node_tree.nodes if n.bl_idname == 'ShaderNodeTexImage')
    assert not tex.image.packed_file
    before_objects = len(bpy.data.objects)
    try:
        bpy.ops.ra1nyxin_menu.import_mc(filepath=invalid)
        raise AssertionError('invalid dimensions accepted')
    except RuntimeError:
        pass
    assert len(bpy.data.objects) == before_objects
    settings.mc_arm = 'SLIM'
    try:
        bpy.ops.ra1nyxin_menu.import_mc(filepath=legacy)
        raise AssertionError('legacy slim accepted')
    except RuntimeError:
        pass
    print('PASS legacy and invalid skins')

addon.unregister()
print('Minecraft skin import tests passed')
