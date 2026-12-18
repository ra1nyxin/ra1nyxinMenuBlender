import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import bpy
import ra1nyxinMenu as addon

addon.register()
s = bpy.context.scene.ra1nyxin_menu
s.ground_resolution = 20
s.rain_count = 50
s.tree_count = 10
s.grass_count = 20
for section in ('SKY', 'GROUND', 'FOG', 'RAIN', 'LIGHT', 'TREE', 'GRASS'):
    s.section = section
    assert bpy.ops.ra1nyxin_menu.generate() == {'FINISHED'}, section
    print("PASS", section, flush=True)

ground = bpy.data.objects['ra1nyxin Ground']
assert len(ground.data.polygons) == 400
assert len([o for o in bpy.context.scene.objects if o.name.startswith('Tree')]) == 10
assert len([o for o in bpy.context.scene.objects if o.name.startswith('Grass')]) == 20
rain = bpy.data.objects['ra1nyxin Rain']
def positions(frame):
    bpy.context.scene.frame_set(frame)
    evaluated = rain.evaluated_get(bpy.context.evaluated_depsgraph_get())
    mesh = evaluated.to_mesh()
    result = [v.co.copy() for v in mesh.vertices]
    evaluated.to_mesh_clear()
    return result
first, later = positions(1), positions(3)
assert abs(first[0].z - later[0].z) > 0.01
assert abs((first[2] - first[0]).length - (later[2] - later[0]).length) < 0.0001
for ground_type in ('FLAT', 'MOUNTAINS'):
    s.section = 'GROUND'
    s.ground_type = ground_type
    assert bpy.ops.ra1nyxin_menu.generate() == {'FINISHED'}
assert max(abs(v.co.z) for v in bpy.context.active_object.data.vertices) > 0
addon.unregister()
assert not hasattr(bpy.types.Scene, "ra1nyxin_menu")
print("All smoke tests passed")

