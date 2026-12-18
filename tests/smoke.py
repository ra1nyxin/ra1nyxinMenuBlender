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

# Exercise the new branches under the same localized Blender session.
s.sky_clouds = True
generate('SKY')
world_nodes = bpy.context.scene.world.node_tree.nodes
assert any(n.bl_idname == 'ShaderNodeTexNoise' for n in world_nodes)
s.ground_center = (5, -3, 2)
s.ground_rectangular = True
s.ground_size = 40
s.ground_y_size = 24
for terrain in ('DUNES', 'CRATER'):
    s.ground_type = terrain
    generate('GROUND')
    surface = bpy.context.active_object
    assert abs(surface.dimensions.x - 40) < 0.001
    assert abs(surface.dimensions.y - 24) < 0.001
    assert abs(surface.location.x - 5) < 0.001
    assert max(v.co.z for v in surface.data.vertices) - min(v.co.z for v in surface.data.vertices) > 0.1
s.fog_center = (4, -5)
s.fog_falloff = 0.8
generate('FOG')
fog2 = next(o for o in bpy.context.scene.objects if o.name.startswith('ra1nyxin Fog.') and o.location.x == 4)
assert abs(fog2.location.y + 5) < 0.001
assert any(n.bl_idname == 'ShaderNodeSeparateXYZ' for n in fog2.data.materials[0].node_tree.nodes)
s.rain_center = (2, 3)
s.rain_speed_variation = 0.8
generate('RAIN')
rain2 = next(o for o in bpy.context.scene.objects if o.name.startswith('ra1nyxin Rain.') and o.location.x == 2)
speeds = rain2.data.attributes['rain_speed_factor'].data
assert abs(speeds[0].value - speeds[4].value) > 0.00001
for light_type in ('POINT', 'SPOT'):
    s.light_type = light_type
    before = set(bpy.data.objects)
    generate('LIGHT')
    lights = [o for o in bpy.data.objects if o not in before and o.type == 'LIGHT']
    assert lights and all(o.data.type == light_type for o in lights)
    if light_type == 'SPOT':
        assert abs(lights[0].data.spot_size - s.light_spot_size) < 0.0001
s.ground_type = 'FLAT'
s.ground_falloff = 0
generate('GROUND')
surface = bpy.context.active_object
s.tree_type = 'PALM'
s.tree_count = 12
s.tree_spacing = 3
before = set(bpy.data.objects)
generate('TREE')
trees = [o for o in bpy.data.objects if o not in before]
assert len(trees) == s.tree_count
for i, a in enumerate(trees):
    for b in trees[i+1:]:
        assert ((a.location.x-b.location.x)**2 + (a.location.y-b.location.y)**2) ** 0.5 >= 2.999
assert len(trees[0].data.polygons) > 20
s.grass_segments = 5
s.grass_spacing = 1
s.grass_count = 15
before = set(bpy.data.objects)
generate('GRASS')
grasses = [o for o in bpy.data.objects if o not in before]
assert len(grasses) == s.grass_count
assert len(grasses[0].data.polygons) == s.grass_blades * s.grass_segments
for i, a in enumerate(grasses):
    for b in grasses[i+1:]:
        assert ((a.location.x-b.location.x)**2 + (a.location.y-b.location.y)**2) ** 0.5 >= 0.999
# Impossible filter produces no empty collection or orphaned plant mesh.
s.tree_min_height = 100
s.tree_max_height = 101
before_collections = len(bpy.data.collections)
before_meshes = len(bpy.data.meshes)
generate('TREE')
assert len(bpy.data.collections) == before_collections
assert len(bpy.data.meshes) == before_meshes
print('Extended generator tests passed')

addon.unregister()
assert not hasattr(bpy.types.Scene, 'ra1nyxin_menu')
print('All localized and feature tests passed')

