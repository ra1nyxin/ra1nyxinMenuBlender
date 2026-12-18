import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import bpy
import ra1nyxinMenu as addon

# Reproduce localized default node names and exercise all material-producing generators.
bpy.context.preferences.view.language = 'zh_HANS'
bpy.context.preferences.view.use_translate_interface = True
addon.register()
s = bpy.context.scene.ra1nyxin_menu
s.ground_resolution = 20
s.rain_count = 50
s.tree_count = 10
s.grass_count = 20

def generate(section):
    s.section = section
    result = bpy.ops.ra1nyxin_menu.generate()
    assert result == {'FINISHED'}, (section, result)
    print("PASS", section, flush=True)

s.sky_sun_disc = False
s.sky_altitude = 1000
generate('SKY')
sky = next(n for n in bpy.context.scene.world.node_tree.nodes if n.bl_idname == 'ShaderNodeTexSky')
assert not sky.sun_disc and sky.altitude == 1000
s.ground_base = 3
s.ground_falloff = 0.5
s.ground_smooth = False
generate('GROUND')
ground = bpy.context.active_object
assert len(ground.data.polygons) == 400
assert not ground.data.polygons[0].use_smooth
for mat in [ground.data.materials[0]]:
    bsdf = next(n for n in mat.node_tree.nodes if n.bl_idname == 'ShaderNodeBsdfPrincipled')
    assert bsdf.outputs['BSDF'].is_linked
s.fog_noise_detail = 4
generate('FOG')
fog = bpy.data.objects['ra1nyxin Fog']
tex = next(n for n in fog.data.materials[0].node_tree.nodes if n.bl_idname == 'ShaderNodeTexNoise')
assert tex.inputs['Detail'].default_value == 4
s.rain_variation = 0.7
s.rain_direction = 1.0
generate('RAIN')
s.light_use_fill = False
s.light_angle = 0.5
generate('LIGHT')
assert bpy.data.objects.get('ra1nyxin Fill') is None
assert bpy.data.objects.get('ra1nyxin Rim') is not None
s.tree_type = 'ROUND'
s.tree_align = True
generate('TREE')
s.grass_align = True
generate('GRASS')
assert len([o for o in bpy.context.scene.objects if o.name.startswith('Tree')]) == 10
assert len([o for o in bpy.context.scene.objects if o.name.startswith('Grass')]) == 20
tree = bpy.data.objects['Tree']
assert tree.rotation_mode == 'QUATERNION'
assert len(tree.data.vertices) > 50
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
assert abs((first[2] - first[0]).length - (first[6] - first[4]).length) > 0.0001
s.ground_falloff = 0
s.ground_type = 'FLAT'
generate('GROUND')
assert all(abs(v.co.z - 3) < 0.0001 for v in bpy.context.active_object.data.vertices)
s.ground_type = 'MOUNTAINS'
generate('GROUND')
assert max(v.co.z for v in bpy.context.active_object.data.vertices) > 3
s.tree_type = 'PINE'
generate('TREE')
assert len(bpy.data.objects['Tree.010'].data.vertices) != len(tree.data.vertices)
addon.unregister()
assert not hasattr(bpy.types.Scene, 'ra1nyxin_menu')
print('All localized and feature tests passed')

