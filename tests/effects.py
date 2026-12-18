import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import bpy
import ra1nyxinMenu as addon
from ra1nyxinMenu.effects import PRESETS, MATERIALS
bpy.context.preferences.view.language = 'zh_HANS'
bpy.context.preferences.view.use_translate_interface = True
addon.register()
s = bpy.context.scene.ra1nyxin_menu

for section, presets in PRESETS.items():
    s.section = section
    for name, (_, fields) in presets.items():
        setattr(s, section.lower() + '_preset', name)
        assert bpy.ops.ra1nyxin_menu.apply_preset() == {'FINISHED'}
        for field, expected in fields.items():
            actual = getattr(s, field)
            if isinstance(expected, tuple):
                assert all(abs(a-b) < 1e-5 for a,b in zip(actual, expected)), (section,name,field)
            else:
                assert abs(actual - expected) < 1e-5, (section,name,field)
print('All scene presets passed')

s.section='DUST'
s.dust_count=20
s.dust_speed=1
s.dust_drift=0.3
assert bpy.ops.ra1nyxin_menu.generate() == {'FINISHED'}
dust=bpy.data.objects['ra1nyxin Dust']
assert len(dust.data.vertices)==120 and len(dust.data.polygons)==160
def coords(frame):
    bpy.context.scene.frame_set(frame)
    evaluated=dust.evaluated_get(bpy.context.evaluated_depsgraph_get())
    mesh=evaluated.to_mesh()
    result=[v.co.copy() for v in mesh.vertices]
    evaluated.to_mesh_clear()
    return result
a,b=coords(1),coords(20)
assert (a[0]-b[0]).length > 0.001
assert abs((a[0]-a[1]).length-(b[0]-b[1]).length)<1e-5
assert (a[0]-b[0]-(a[6]-b[6])).length>0.001
print('Dust geometry and animation passed')

bpy.ops.mesh.primitive_cube_add()
obj=bpy.context.active_object
other=obj.copy()
bpy.context.scene.collection.objects.link(other)
assert obj.data == other.data
old=bpy.data.materials.new('original')
obj.data.materials.append(old)
s.section='MATERIAL'
for key in MATERIALS:
    s.material_preset=key
    assert bpy.ops.ra1nyxin_menu.apply_preset() == {'FINISHED'}
    assert bpy.ops.ra1nyxin_menu.generate() == {'FINISHED'},key
    mat=obj.active_material
    node=next(n for n in mat.node_tree.nodes if n.bl_idname=='ShaderNodeBsdfPrincipled')
    assert abs(node.inputs['Metallic'].default_value-s.mat_metallic)<1e-5
    assert abs(node.inputs['Transmission Weight'].default_value-s.mat_transmission)<1e-5
    if key=='TILE':
        assert any(n.bl_idname=='ShaderNodeTexBrick' for n in mat.node_tree.nodes)
    print('MATERIAL PASS',key)
assert other.data.materials[0] == old
assert obj.data != other.data
# Replacing one active material slot leaves other slots intact.
second=bpy.data.materials.new('second')
obj.data.materials.append(second)
obj.active_material_index=0
s.material_preset='GLASS'
bpy.ops.ra1nyxin_menu.apply_preset()
assert bpy.ops.ra1nyxin_menu.generate() == {'FINISHED'}
assert obj.data.materials[1] == second

# Selecting an emissive preset applies its settings immediately, including after a different preset.
s.section='MATERIAL'
s.material_preset='STEEL'
s.material_preset='NEON'
assert s.mat_emission == 8
assert bpy.ops.ra1nyxin_menu.generate() == {'FINISHED'}
node=next(n for n in obj.active_material.node_tree.nodes if n.bl_idname=='ShaderNodeBsdfPrincipled')
assert node.inputs['Emission Strength'].default_value == 8
s.material_preset='WOOD'
assert s.mat_emission == 0
print('Automatic emissive preset passed')

# Wood relief changes evaluated geometry without editing the source mesh.
s.material_preset='WOOD'
assert bpy.ops.ra1nyxin_menu.apply_preset() == {'FINISHED'}
assert s.mat_geometry
unrelated = obj.modifiers.new('User subdivision', 'SUBSURF')
unrelated.levels = 0
assert bpy.ops.ra1nyxin_menu.generate() == {'FINISHED'}
owned = obj['_ra1nyxin_material_modifiers']
sub = obj.modifiers[owned['subdivision']]
disp = obj.modifiers[owned['displace']]
assert sub.subdivision_type == 'SIMPLE' and disp.strength > 0
assert len(obj.data.vertices) == 8
def evaluated_coords():
    bpy.context.view_layer.update()
    evaluated = obj.evaluated_get(bpy.context.evaluated_depsgraph_get())
    mesh = evaluated.to_mesh()
    coords = [v.co.copy() for v in mesh.vertices]
    evaluated.to_mesh_clear()
    return coords
relief = evaluated_coords()
disp.show_viewport = False
flat = evaluated_coords()
disp.show_viewport = True
assert len(relief) > len(obj.data.vertices)
assert max((a-b).length for a,b in zip(relief, flat)) > 0.001
assert bpy.ops.ra1nyxin_menu.generate() == {'FINISHED'}
assert len([m for m in obj.modifiers if m.type == 'DISPLACE']) == 1
s.material_preset='EMISSION'
assert bpy.ops.ra1nyxin_menu.apply_preset() == {'FINISHED'}
assert s.mat_emission > 0 and not s.mat_geometry
assert bpy.ops.ra1nyxin_menu.generate() == {'FINISHED'}
assert unrelated.name in obj.modifiers
assert not any(m.type == 'DISPLACE' for m in obj.modifiers)
s.material_preset='PLUSH'
assert bpy.ops.ra1nyxin_menu.apply_preset() == {'FINISHED'}
assert s.mat_sheen > 0 and s.mat_emission == 0
s.material_preset='CREAM'
assert bpy.ops.ra1nyxin_menu.apply_preset() == {'FINISHED'}
assert s.mat_subsurface > 0 and s.mat_sheen == 0
print('Wood geometry and material switching passed')

addon.unregister()
print('All new feature checks passed')

