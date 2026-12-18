bl_info = {
    "name": "ra1nyxinMenu",
    "author": "ra1nyxin",
    "version": (0, 3, 0),
    "blender": (4, 2, 0),
    "location": "View3D > Sidebar > ra1nyxin",
    "description": "Scene generators for skies, terrain, fog, rain, lighting, trees and grass",
    "category": "3D View",
}

import math
import random

import bpy
from bpy.props import BoolProperty, EnumProperty, FloatProperty, FloatVectorProperty, IntProperty, PointerProperty
from mathutils import Matrix, Quaternion, Vector, noise
from mathutils.bvhtree import BVHTree


def material(name, color, roughness=0.8):
    mat = bpy.data.materials.new(name)
    mat.diffuse_color = (*color, 1)
    mat.use_nodes = True
    nodes = mat.node_tree.nodes
    nodes.clear()
    node = nodes.new("ShaderNodeBsdfPrincipled")
    output = nodes.new("ShaderNodeOutputMaterial")
    mat.node_tree.links.new(node.outputs["BSDF"], output.inputs["Surface"])
    node.inputs["Base Color"].default_value = (*color, 1)
    node.inputs["Roughness"].default_value = roughness
    return mat


def collection(context, name):
    c = bpy.data.collections.new("ra1nyxin | " + name)
    context.scene.collection.children.link(c)
    return c


def mesh_object(name, verts, faces, coll, mats=(), indices=None):
    mesh = bpy.data.meshes.new(name)
    mesh.from_pydata(verts, [], faces)
    mesh.update()
    obj = bpy.data.objects.new(name, mesh)
    coll.objects.link(obj)
    for mat in mats:
        mesh.materials.append(mat)
    if indices:
        for poly, index in zip(mesh.polygons, indices):
            poly.material_index = index
    return obj


def cylinder(verts, faces, indices, center, radius, height, segments, mat_index=0, top_radius=None):
    x, y, z = center
    top_radius = radius if top_radius is None else top_radius
    start = len(verts)
    for zz, rr in ((z, radius), (z + height, top_radius)):
        for i in range(segments):
            a = 2 * math.pi * i / segments
            verts.append((x + rr * math.cos(a), y + rr * math.sin(a), zz))
    faces.append(tuple(start + i for i in reversed(range(segments))))
    indices.append(mat_index)
    faces.append(tuple(start + segments + i for i in range(segments)))
    indices.append(mat_index)
    for i in range(segments):
        j = (i + 1) % segments
        faces.append((start + i, start + j, start + segments + j, start + segments + i))
        indices.append(mat_index)


def create_tree_mesh(s):
    v, f, ids = [], [], []
    cylinder(v, f, ids, (0, 0, 0), s.tree_trunk_radius, s.tree_height * 0.8, 8, 0, s.tree_trunk_radius * 0.65)
    if s.tree_type == 'PINE':
        for layer in range(s.tree_layers):
            t = layer / max(1, s.tree_layers)
            z = s.tree_height * (0.28 + t * 0.58)
            radius = s.tree_crown_radius * (1 - t * 0.65)
            cylinder(v, f, ids, (0, 0, z), radius, s.tree_height * 0.38, 10, 1, 0.01)
    elif s.tree_type == 'PALM':
        # Curved, tapered fronds radiate from the top of the trunk.
        for i in range(s.tree_fronds):
            angle = 2 * math.pi * i / s.tree_fronds
            dx, dy = math.cos(angle), math.sin(angle)
            start = len(v)
            for j in range(5):
                t = j / 4
                spread = s.tree_crown_radius * t
                z = s.tree_height * (0.8 + 0.12 * math.sin(math.pi * t) - s.tree_droop * t * t)
                width = s.tree_crown_radius * 0.22 * math.sin(math.pi * t)
                v.extend([(dx * spread - dy * width, dy * spread + dx * width, z),
                          (dx * spread + dy * width, dy * spread - dx * width, z)])
            for j in range(4):
                f.append((start + 2*j, start + 2*j+1, start + 2*j+3, start + 2*j+2))
                ids.append(1)
    else:
        # Low-poly ellipsoid canopy.
        segments, rings = 12, 8
        start = len(v)
        for j in range(rings + 1):
            angle = math.pi * j / rings
            for i in range(segments):
                theta = 2 * math.pi * i / segments
                v.append((s.tree_crown_radius * math.sin(angle) * math.cos(theta),
                          s.tree_crown_radius * math.sin(angle) * math.sin(theta),
                          s.tree_height * (0.72 + 0.28 * math.cos(angle))))
        for j in range(rings):
            for i in range(segments):
                a = start + j * segments + i
                b = start + j * segments + (i + 1) % segments
                f.append((a, b, b + segments, a + segments))
                ids.append(1)
    mesh = bpy.data.meshes.new("ra1nyxin Tree Mesh")
    mesh.from_pydata(v, [], f)
    mesh.update()
    mesh.materials.append(material("ra1nyxin Bark", s.tree_bark))
    mesh.materials.append(material("ra1nyxin Leaves", s.tree_leaf))
    for p, idx in zip(mesh.polygons, ids):
        p.material_index = idx
    return mesh


def create_grass_mesh(s):
    verts, faces = [], []
    for i in range(s.grass_blades):
        a = i * math.pi / s.grass_blades
        dx, dy = math.cos(a), math.sin(a)
        base = len(verts)
        for j in range(s.grass_segments + 1):
            t = j / s.grass_segments
            width = s.grass_width * 0.5 * (1 - t * (1 - s.grass_tip))
            bend = s.grass_bend * t * t
            verts.extend([(-dx * width + bend, -dy * width, s.grass_height * t),
                          (dx * width + bend, dy * width, s.grass_height * t)])
        for j in range(s.grass_segments):
            k = base + 2 * j
            faces.append((k, k + 1, k + 3, k + 2))
    mesh = bpy.data.meshes.new("ra1nyxin Grass Mesh")
    mesh.from_pydata(verts, [], faces)
    mesh.update()
    mesh.materials.append(material("ra1nyxin Grass", s.grass_color))
    return mesh


def scatter(context, s, kind):
    surface = context.active_object
    if not surface or surface.type != 'MESH':
        raise ValueError("请先选中要散布的网格表面")
    depsgraph = context.evaluated_depsgraph_get()
    evaluated = surface.evaluated_get(depsgraph)
    bvh = BVHTree.FromObject(evaluated, depsgraph)
    if bvh is None:
        raise ValueError("无法读取选中的网格")
    corners = [evaluated.matrix_world @ Vector(corner) for corner in evaluated.bound_box]
    xmin, xmax = min(v.x for v in corners), max(v.x for v in corners)
    ymin, ymax = min(v.y for v in corners), max(v.y for v in corners)
    zmax = max(v.z for v in corners) + 1
    try:
        inv = evaluated.matrix_world.inverted()
    except ValueError:
        raise ValueError("散布表面的缩放不能为零")
    direction = (inv.to_3x3() @ Vector((0, 0, -1))).normalized()
    is_tree = kind == 'tree'
    count = s.tree_count if is_tree else s.grass_count
    seed = s.tree_seed if is_tree else s.grass_seed
    scale_min = s.tree_scale_min if is_tree else s.grass_scale_min
    scale_max = s.tree_scale_max if is_tree else s.grass_scale_max
    if scale_min > scale_max:
        raise ValueError("最小缩放不能大于最大缩放")
    if (s.tree_min_height > s.tree_max_height if is_tree else s.grass_min_height > s.grass_max_height):
        raise ValueError("最低高度不能大于最高高度")
    mesh = None
    coll = None
    rng = random.Random(seed)
    placed = 0
    spacing = s.tree_spacing if is_tree else s.grass_spacing
    grid = {}
    for _ in range(count * 10):
        if placed >= count:
            break
        world_origin = Vector((rng.uniform(xmin, xmax), rng.uniform(ymin, ymax), zmax))
        hit, normal, _, _ = bvh.ray_cast(inv @ world_origin, direction)
        if hit is None:
            continue
        world_normal = (inv.transposed().to_3x3() @ normal).normalized()
        max_slope = s.tree_slope if is_tree else s.grass_slope
        if world_normal.z < math.cos(max_slope):
            continue
        location = evaluated.matrix_world @ hit
        min_height = s.tree_min_height if is_tree else s.grass_min_height
        max_height = s.tree_max_height if is_tree else s.grass_max_height
        if not min_height <= location.z <= max_height:
            continue
        if spacing > 0:
            cell = (math.floor(location.x / spacing), math.floor(location.y / spacing))
            nearby = (point for dx in (-1, 0, 1) for dy in (-1, 0, 1)
                      for point in grid.get((cell[0] + dx, cell[1] + dy), ()))
            if any((location.x - x) ** 2 + (location.y - y) ** 2 < spacing ** 2 for x, y in nearby):
                continue
            grid.setdefault(cell, []).append((location.x, location.y))
        if mesh is None:
            mesh = create_tree_mesh(s) if is_tree else create_grass_mesh(s)
            coll = collection(context, "树林" if is_tree else "草地")
        obj = bpy.data.objects.new("Tree" if is_tree else "Grass", mesh)
        coll.objects.link(obj)
        obj.location = location
        align = s.tree_align if is_tree else s.grass_align
        angle = rng.uniform(0, 2 * math.pi)
        if align:
            obj.rotation_mode = 'QUATERNION'
            obj.rotation_quaternion = world_normal.to_track_quat('Z', 'Y') @ Quaternion((0, 0, 1), angle)
        else:
            obj.rotation_euler.z = angle
        scale = rng.uniform(scale_min, scale_max)
        obj.scale = (scale, scale, scale)
        placed += 1
    return placed


class RM_Settings(bpy.types.PropertyGroup):
    section: EnumProperty(name="生成器", items=[('SKY', "天空", ""), ('GROUND', "地面", ""), ('FOG', "体积雾", ""), ('RAIN', "下雨", ""), ('LIGHT', "光影", ""), ('TREE', "树林", ""), ('GRASS', "草地", "")])
    sky_elevation: FloatProperty(name="太阳高度", subtype='ANGLE', default=0.5, min=-1.5, max=1.5)
    sky_rotation: FloatProperty(name="太阳方位", subtype='ANGLE', default=0.0)
    sky_strength: FloatProperty(name="天空强度", default=1.0, min=0, max=20)
    sky_size: FloatProperty(name="太阳角直径", subtype='ANGLE', default=0.00918, min=0.001, max=0.2)
    sky_intensity: FloatProperty(name="太阳强度", default=1.0, min=0, max=20)
    sky_air: FloatProperty(name="空气密度", default=1.0, min=0, max=10)
    sky_dust: FloatProperty(name="尘埃密度", default=1.0, min=0, max=10)
    sky_sun_disc: BoolProperty(name="显示太阳", default=True)
    sky_altitude: FloatProperty(name="观察海拔", default=0, min=0, max=60000, subtype='DISTANCE')
    sky_clouds: BoolProperty(name="程序云层", default=False)
    sky_cloud_scale: FloatProperty(name="云层尺度", default=5, min=0.1, max=100)
    sky_cloud_coverage: FloatProperty(name="云量", default=0.5, min=0.01, max=0.99)
    sky_cloud_opacity: FloatProperty(name="云层不透明度", default=0.6, min=0, max=1)
    sky_cloud_color: FloatVectorProperty(name="云层颜色", subtype='COLOR', size=3, min=0, max=1, default=(0.8, 0.85, 0.9))
    sky_ozone: FloatProperty(name="臭氧密度", default=1.0, min=0, max=10)
    ground_type: EnumProperty(name="地形", items=[('FLAT', "平地", ""), ('HILLS', "丘陵", ""), ('MOUNTAINS', "山地", ""), ('DUNES', "沙丘", ""), ('CRATER', "陨石坑", "")], default='HILLS')
    ground_size: FloatProperty(name="尺寸", default=40, min=0.1, max=1000, subtype='DISTANCE')
    ground_resolution: IntProperty(name="每边网格数", default=100, min=2, max=500)
    ground_height: FloatProperty(name="高度", default=4, min=0, max=200, subtype='DISTANCE')
    ground_scale: FloatProperty(name="地形尺度", default=0.12, min=0.001, max=10)
    ground_detail: IntProperty(name="细节层数", default=4, min=1, max=8)
    ground_roughness: FloatProperty(name="细节衰减", default=0.5, min=0, max=1)
    ground_seed: IntProperty(name="随机种子", default=1, min=0)
    ground_center: FloatVectorProperty(name="中心位置", subtype='XYZ', size=3, default=(0, 0, 0))
    ground_rectangular: BoolProperty(name="自定义纵向尺寸", default=False)
    ground_y_size: FloatProperty(name="纵向尺寸", default=40, min=0.1, max=1000, subtype='DISTANCE')
    ground_ridge: FloatProperty(name="沙丘方向", subtype='ANGLE', default=0)
    ground_crater_depth: FloatProperty(name="坑深", default=3, min=0, max=200)
    ground_base: FloatProperty(name="基础高度", default=0, min=-1000, max=1000, subtype='DISTANCE')
    ground_falloff: FloatProperty(name="边缘下降", default=0, min=0, max=1, description="向边缘平滑降低地形，适合岛屿")
    ground_smooth: BoolProperty(name="平滑着色", default=True)
    ground_color: FloatVectorProperty(name="地面颜色", subtype='COLOR', size=3, min=0, max=1, default=(0.19, 0.25, 0.12))
    fog_size: FloatVectorProperty(name="范围", subtype='XYZ', size=3, default=(40, 40, 12), min=0.1, max=1000)
    fog_height: FloatProperty(name="中心高度", default=4, subtype='DISTANCE')
    fog_density: FloatProperty(name="密度", default=0.03, min=0, max=10)
    fog_color: FloatVectorProperty(name="颜色", subtype='COLOR', size=3, min=0, max=1, default=(0.8, 0.85, 0.9))
    fog_anisotropy: FloatProperty(name="各向异性", default=0.2, min=-0.99, max=0.99)
    fog_noise: FloatProperty(name="噪声强度", default=0.35, min=0, max=1)
    fog_center: FloatVectorProperty(name="水平位置 (XY)", size=2, default=(0, 0))
    fog_falloff: FloatProperty(name="高度衰减", default=0, min=0, max=1, description="雾密度随高度降低")
    fog_noise_detail: FloatProperty(name="噪声细节", default=2, min=0, max=15)
    fog_noise_roughness: FloatProperty(name="噪声粗糙度", default=0.5, min=0, max=1)
    fog_noise_distortion: FloatProperty(name="噪声扭曲", default=0, min=0, max=20)
    fog_noise_scale: FloatProperty(name="噪声尺度", default=1.0, min=0.001, max=100)
    rain_count: IntProperty(name="雨滴数量", default=1500, min=1, max=30000)
    rain_size: FloatVectorProperty(name="范围", subtype='XYZ', size=3, default=(30, 30, 20), min=0.1, max=1000)
    rain_height: FloatProperty(name="中心高度", default=10, subtype='DISTANCE')
    rain_length: FloatProperty(name="雨线长度", default=0.7, min=0.01, max=20)
    rain_width: FloatProperty(name="雨线宽度", default=0.015, min=0.001, max=1)
    rain_speed: FloatProperty(name="每帧下落距离", default=0.5, min=0.01, max=20)
    rain_wind: FloatProperty(name="风倾斜", default=0.15, min=-3, max=3)
    rain_center: FloatVectorProperty(name="水平位置 (XY)", size=2, default=(0, 0))
    rain_speed_variation: FloatProperty(name="速度变化", default=0, min=0, max=0.9)
    rain_roughness: FloatProperty(name="材质粗糙度", default=0.15, min=0, max=1)
    rain_variation: FloatProperty(name="雨线长度变化", default=0.35, min=0, max=0.95)
    rain_direction: FloatProperty(name="风向", subtype='ANGLE', default=0)
    rain_seed: IntProperty(name="随机种子", default=1, min=0)
    rain_color: FloatVectorProperty(name="颜色", subtype='COLOR', size=3, min=0, max=1, default=(0.55, 0.68, 0.8))
    light_power: FloatProperty(name="主灯能量", default=1000, min=0, max=1000000)
    light_fill: FloatProperty(name="补光比例", default=0.35, min=0, max=5)
    light_rim: FloatProperty(name="轮廓光比例", default=0.6, min=0, max=5)
    light_distance: FloatProperty(name="灯光距离", default=8, min=0.1, max=1000)
    light_height: FloatProperty(name="灯光高度", default=5, min=-1000, max=1000)
    light_size: FloatProperty(name="灯光尺寸", default=4, min=0.01, max=100)
    light_color: FloatVectorProperty(name="主灯颜色", subtype='COLOR', size=3, min=0, max=1, default=(1.0, 0.85, 0.7))
    light_type: EnumProperty(name="灯光类型", items=[('AREA', "区域光", ""), ('POINT', "点光源", ""), ('SPOT', "聚光灯", "")], default='AREA')
    light_spot_size: FloatProperty(name="聚光角度", subtype='ANGLE', default=0.9, min=0.01, max=math.pi)
    light_spot_blend: FloatProperty(name="聚光边缘柔和度", default=0.3, min=0, max=1)
    light_angle: FloatProperty(name="灯组旋转", subtype='ANGLE', default=0)
    light_fill_color: FloatVectorProperty(name="补光颜色", subtype='COLOR', size=3, min=0, max=1, default=(0.65, 0.78, 1))
    light_rim_color: FloatVectorProperty(name="轮廓光颜色", subtype='COLOR', size=3, min=0, max=1, default=(1, 1, 1))
    light_use_fill: BoolProperty(name="启用补光", default=True)
    light_use_rim: BoolProperty(name="启用轮廓光", default=True)
    light_target: FloatVectorProperty(name="目标位置", subtype='XYZ', size=3, default=(0, 0, 0))
    tree_type: EnumProperty(name="树形", items=[('PINE', "针叶树", ""), ('ROUND', "阔叶树", ""), ('PALM', "棕榈树", "")], default='PINE')
    tree_fronds: IntProperty(name="棕榈叶数量", default=8, min=3, max=32)
    tree_droop: FloatProperty(name="棕榈叶下垂", default=0.18, min=0, max=1)
    tree_spacing: FloatProperty(name="最小水平间距", default=0, min=0, max=100, subtype='DISTANCE')
    tree_align: BoolProperty(name="沿表面法线生长", default=False)
    tree_min_height: FloatProperty(name="最低散布高度", default=-1000, min=-10000, max=10000)
    tree_max_height: FloatProperty(name="最高散布高度", default=1000, min=-10000, max=10000)
    tree_count: IntProperty(name="数量", default=120, min=1, max=10000)
    tree_seed: IntProperty(name="随机种子", default=1, min=0)
    tree_height: FloatProperty(name="树高", default=5, min=0.1, max=100)
    tree_trunk_radius: FloatProperty(name="树干半径", default=0.18, min=0.01, max=10)
    tree_crown_radius: FloatProperty(name="树冠半径", default=1.5, min=0.05, max=50)
    tree_layers: IntProperty(name="树冠层数", default=4, min=1, max=10)
    tree_scale_min: FloatProperty(name="最小缩放", default=0.7, min=0.01, max=10)
    tree_scale_max: FloatProperty(name="最大缩放", default=1.3, min=0.01, max=10)
    tree_slope: FloatProperty(name="最大坡度", subtype='ANGLE', default=0.8, min=0, max=1.5707)
    tree_bark: FloatVectorProperty(name="树干颜色", subtype='COLOR', size=3, min=0, max=1, default=(0.16, 0.07, 0.03))
    tree_leaf: FloatVectorProperty(name="树叶颜色", subtype='COLOR', size=3, min=0, max=1, default=(0.05, 0.22, 0.06))
    grass_segments: IntProperty(name="叶片分段", default=3, min=1, max=12)
    grass_tip: FloatProperty(name="叶尖宽度比例", default=0.12, min=0, max=1)
    grass_spacing: FloatProperty(name="最小水平间距", default=0, min=0, max=100, subtype='DISTANCE')
    grass_align: BoolProperty(name="沿表面法线生长", default=False)
    grass_min_height: FloatProperty(name="最低散布高度", default=-1000, min=-10000, max=10000)
    grass_max_height: FloatProperty(name="最高散布高度", default=1000, min=-10000, max=10000)
    grass_count: IntProperty(name="草丛数量", default=1500, min=1, max=30000)
    grass_seed: IntProperty(name="随机种子", default=1, min=0)
    grass_height: FloatProperty(name="草高", default=0.7, min=0.01, max=20)
    grass_width: FloatProperty(name="草宽", default=0.15, min=0.001, max=10)
    grass_bend: FloatProperty(name="弯曲", default=0.1, min=-10, max=10)
    grass_blades: IntProperty(name="每丛叶片数", default=3, min=1, max=12)
    grass_scale_min: FloatProperty(name="最小缩放", default=0.6, min=0.01, max=10)
    grass_scale_max: FloatProperty(name="最大缩放", default=1.4, min=0.01, max=10)
    grass_slope: FloatProperty(name="最大坡度", subtype='ANGLE', default=1.0, min=0, max=1.5707)
    grass_color: FloatVectorProperty(name="颜色", subtype='COLOR', size=3, min=0, max=1, default=(0.09, 0.28, 0.05))


def generate_sky(context, s):
    world = bpy.data.worlds.new("ra1nyxin Sky")
    world.use_nodes = True
    nodes = world.node_tree.nodes
    nodes.clear()
    output = nodes.new("ShaderNodeOutputWorld")
    background = nodes.new("ShaderNodeBackground")
    sky = nodes.new("ShaderNodeTexSky")
    sky.sky_type = 'SINGLE_SCATTERING' if bpy.app.version >= (5, 3, 0) else 'NISHITA'
    sky.sun_elevation, sky.sun_rotation = s.sky_elevation, s.sky_rotation
    sky.sun_size, sky.sun_intensity = s.sky_size, s.sky_intensity
    sky.sun_disc, sky.altitude = s.sky_sun_disc, s.sky_altitude
    sky.air_density, sky.ozone_density = s.sky_air, s.sky_ozone
    if hasattr(sky, "aerosol_density"):
        sky.aerosol_density = s.sky_dust
    else:
        sky.dust_density = s.sky_dust
    background.inputs["Strength"].default_value = s.sky_strength
    if s.sky_clouds:
        texcoord = nodes.new("ShaderNodeTexCoord")
        clouds = nodes.new("ShaderNodeTexNoise")
        clouds.inputs["Scale"].default_value = s.sky_cloud_scale
        clouds.inputs["Detail"].default_value = 5
        ramp = nodes.new("ShaderNodeMapRange")
        ramp.clamp = True
        ramp.inputs["From Min"].default_value = 1 - s.sky_cloud_coverage
        ramp.inputs["From Max"].default_value = min(1, 1 - s.sky_cloud_coverage + 0.2)
        ramp.inputs["To Max"].default_value = s.sky_cloud_opacity
        mix = nodes.new("ShaderNodeMixRGB")
        mix.blend_type = 'MIX'
        mix.inputs[2].default_value = (*s.sky_cloud_color, 1)
        world.node_tree.links.new(texcoord.outputs["Generated"], clouds.inputs["Vector"])
        world.node_tree.links.new(clouds.outputs["Fac"], ramp.inputs["Value"])
        world.node_tree.links.new(ramp.outputs["Result"], mix.inputs[0])
        world.node_tree.links.new(sky.outputs["Color"], mix.inputs[1])
        world.node_tree.links.new(mix.outputs["Color"], background.inputs["Color"])
    else:
        world.node_tree.links.new(sky.outputs["Color"], background.inputs["Color"])
    world.node_tree.links.new(background.outputs["Background"], output.inputs["Surface"])
    context.scene.world = world


def generate_ground(context, s):
    n = s.ground_resolution
    verts, faces = [], []
    y_size = s.ground_y_size if s.ground_rectangular else s.ground_size
    rng = random.Random(s.ground_seed)
    ox, oy = rng.uniform(-1000, 1000), rng.uniform(-1000, 1000)
    for y in range(n + 1):
        for x in range(n + 1):
            px = (x / n - 0.5) * s.ground_size
            py = (y / n - 0.5) * y_size
            height = 0
            amplitude, frequency = 1, 1
            if s.ground_type in {'HILLS', 'MOUNTAINS', 'DUNES', 'CRATER'}:
                for _ in range(s.ground_detail):
                    value = noise.noise_vector(Vector((px * s.ground_scale * frequency + ox, py * s.ground_scale * frequency + oy, 0))).x
                    height += value * amplitude
                    frequency *= 2
                    amplitude *= s.ground_roughness
                height *= s.ground_height
                if s.ground_type == 'MOUNTAINS':
                    height = abs(height) * 1.8
                elif s.ground_type == 'DUNES':
                    axis = px * math.cos(s.ground_ridge) + py * math.sin(s.ground_ridge)
                    height = s.ground_height * (0.5 * math.sin(axis * s.ground_scale * 5 + height * 0.2) + height * 0.05)
                elif s.ground_type == 'CRATER':
                    radius = math.sqrt((2 * px / s.ground_size) ** 2 + (2 * py / y_size) ** 2)
                    height = height * 0.15 - s.ground_crater_depth * math.exp(-((radius / 0.48) ** 4)) + s.ground_height * 0.5 * math.exp(-((radius - 0.55) / 0.12) ** 2)
            if s.ground_falloff:
                radius = min(1.0, math.sqrt((2 * px / s.ground_size) ** 2 + (2 * py / y_size) ** 2))
                height -= s.ground_height * s.ground_falloff * radius * radius
            verts.append((px, py, height + s.ground_base))
    for y in range(n):
        for x in range(n):
            i = y * (n + 1) + x
            faces.append((i, i + 1, i + n + 2, i + n + 1))
    obj = mesh_object("ra1nyxin Ground", verts, faces, collection(context, "地面"), [material("ra1nyxin Ground", s.ground_color)])
    obj.location = s.ground_center
    for face in obj.data.polygons:
        face.use_smooth = s.ground_smooth
    bpy.ops.object.select_all(action='DESELECT')
    obj.select_set(True)
    context.view_layer.objects.active = obj


def generate_fog(context, s):
    sx, sy, sz = (v / 2 for v in s.fog_size)
    verts = [(x, y, z) for z in (-sz, sz) for y in (-sy, sy) for x in (-sx, sx)]
    faces = [(0, 2, 3, 1), (4, 5, 7, 6), (0, 1, 5, 4), (2, 6, 7, 3), (0, 4, 6, 2), (1, 3, 7, 5)]
    mat = bpy.data.materials.new("ra1nyxin Fog")
    mat.use_nodes = True
    nodes = mat.node_tree.nodes
    nodes.clear()
    out = nodes.new("ShaderNodeOutputMaterial")
    volume = nodes.new("ShaderNodeVolumePrincipled")
    volume.inputs["Color"].default_value = (*s.fog_color, 1)
    volume.inputs["Anisotropy"].default_value = s.fog_anisotropy
    tex = nodes.new("ShaderNodeTexNoise")
    tex.inputs["Scale"].default_value = s.fog_noise_scale
    tex.inputs["Detail"].default_value = s.fog_noise_detail
    tex.inputs["Roughness"].default_value = s.fog_noise_roughness
    tex.inputs["Distortion"].default_value = s.fog_noise_distortion
    mix = nodes.new("ShaderNodeMapRange")
    mix.inputs["From Min"].default_value = 0
    mix.inputs["From Max"].default_value = 1
    mix.inputs["To Min"].default_value = s.fog_density * (1 - s.fog_noise)
    mix.inputs["To Max"].default_value = s.fog_density
    links = mat.node_tree.links
    links.new(tex.outputs["Fac"], mix.inputs["Value"])
    if s.fog_falloff:
        texcoord = nodes.new("ShaderNodeTexCoord")
        separate = nodes.new("ShaderNodeSeparateXYZ")
        multiply = nodes.new("ShaderNodeMath")
        multiply.operation = 'MULTIPLY'
        multiply.inputs[1].default_value = s.fog_falloff
        subtract = nodes.new("ShaderNodeMath")
        subtract.operation = 'SUBTRACT'
        subtract.inputs[0].default_value = 1
        density = nodes.new("ShaderNodeMath")
        density.operation = 'MULTIPLY'
        links.new(texcoord.outputs["Generated"], separate.inputs["Vector"])
        links.new(separate.outputs["Z"], multiply.inputs[0])
        links.new(multiply.outputs[0], subtract.inputs[1])
        links.new(mix.outputs["Result"], density.inputs[0])
        links.new(subtract.outputs[0], density.inputs[1])
        links.new(density.outputs[0], volume.inputs["Density"])
    else:
        links.new(mix.outputs["Result"], volume.inputs["Density"])
    links.new(volume.outputs["Volume"], out.inputs["Volume"])
    obj = mesh_object("ra1nyxin Fog", verts, faces, collection(context, "体积雾"), [mat])
    obj.location = (s.fog_center[0], s.fog_center[1], s.fog_height)
    obj.display_type = 'WIRE'


def generate_rain(context, s):
    rng = random.Random(s.rain_seed)
    verts, faces = [], []
    sx, sy, sz = s.rain_size
    # A vertical streak with cyclic movement, wrapped independently inside the volume.
    coll = collection(context, "雨")
    mat = material("ra1nyxin Rain", s.rain_color, s.rain_roughness)
    speeds = []
    for i in range(s.rain_count):
        x, y = rng.uniform(-sx / 2, sx / 2), rng.uniform(-sy / 2, sy / 2)
        z = rng.uniform(-sz / 2, sz / 2)
        w = s.rain_width / 2
        length = s.rain_length * rng.uniform(1 - s.rain_variation, 1 + s.rain_variation)
        angle = rng.uniform(0, math.pi)
        dx, dy = w * math.cos(angle), w * math.sin(angle)
        wx = s.rain_wind * length * math.cos(s.rain_direction)
        wy = s.rain_wind * length * math.sin(s.rain_direction)
        speeds.append(rng.uniform(1 - s.rain_speed_variation, 1 + s.rain_speed_variation))
        k = len(verts)
        verts.extend([(x-dx, y-dy, z), (x+dx, y+dy, z), (x+dx+wx, y+dy+wy, z+length), (x-dx+wx, y-dy+wy, z+length)])
        faces.append((k, k+1, k+2, k+3))
    obj = mesh_object("ra1nyxin Rain", verts, faces, coll, [mat])
    obj.location = (s.rain_center[0], s.rain_center[1], s.rain_height)
    # Store one phase per streak so its four vertices wrap together.
    phase = obj.data.attributes.new("rain_phase", 'FLOAT', 'POINT')
    for i, value in enumerate(phase.data):
        value.value = verts[i // 4 * 4][2]
    speed_attr = obj.data.attributes.new("rain_speed_factor", 'FLOAT', 'POINT')
    for i, value in enumerate(speed_attr.data):
        value.value = speeds[i // 4]
    group = bpy.data.node_groups.new("ra1nyxin Rain Motion", 'GeometryNodeTree')
    group.interface.new_socket(name="Geometry", in_out='INPUT', socket_type='NodeSocketGeometry')
    group.interface.new_socket(name="Geometry", in_out='OUTPUT', socket_type='NodeSocketGeometry')
    nodes, links = group.nodes, group.links
    inp = nodes.new("NodeGroupInput")
    out = nodes.new("NodeGroupOutput")
    setpos = nodes.new("GeometryNodeSetPosition")
    attr = nodes.new("GeometryNodeInputNamedAttribute")
    attr.data_type = 'FLOAT'
    attr.inputs["Name"].default_value = "rain_phase"
    variation = nodes.new("GeometryNodeInputNamedAttribute")
    variation.data_type = 'FLOAT'
    variation.inputs["Name"].default_value = "rain_speed_factor"
    time = nodes.new("GeometryNodeInputSceneTime")
    def math_node(operation):
        node = nodes.new("ShaderNodeMath")
        node.operation = operation
        return node
    speed = math_node('MULTIPLY')
    speed.inputs[1].default_value = s.rain_speed
    sub = math_node('SUBTRACT')
    add = math_node('ADD')
    add.inputs[1].default_value = sz / 2
    modulo = math_node('FLOORED_MODULO')
    modulo.inputs[1].default_value = sz
    lower = math_node('SUBTRACT')
    lower.inputs[1].default_value = sz / 2
    delta = math_node('SUBTRACT')
    vector = nodes.new("ShaderNodeCombineXYZ")
    links.new(time.outputs["Frame"], speed.inputs[0])
    links.new(attr.outputs["Attribute"], sub.inputs[0])
    varied_speed = math_node('MULTIPLY')
    links.new(speed.outputs[0], varied_speed.inputs[0])
    links.new(variation.outputs["Attribute"], varied_speed.inputs[1])
    links.new(varied_speed.outputs[0], sub.inputs[1])
    links.new(sub.outputs[0], add.inputs[0])
    links.new(add.outputs[0], modulo.inputs[0])
    links.new(modulo.outputs[0], lower.inputs[0])
    links.new(lower.outputs[0], delta.inputs[0])
    links.new(attr.outputs["Attribute"], delta.inputs[1])
    links.new(delta.outputs[0], vector.inputs["Z"])
    links.new(inp.outputs["Geometry"], setpos.inputs["Geometry"])
    links.new(vector.outputs["Vector"], setpos.inputs["Offset"])
    links.new(setpos.outputs["Geometry"], out.inputs["Geometry"])
    modifier = obj.modifiers.new("Rain Motion", 'NODES')
    modifier.node_group = group



def generate_light(context, s):
    coll = collection(context, "光影")
    target = Vector(s.light_target)
    for name, offset, factor, color in (
        ("Key", (s.light_distance, -s.light_distance, s.light_height), 1, s.light_color),
        ("Fill", (-s.light_distance, -s.light_distance, s.light_height * 0.6), s.light_fill if s.light_use_fill else 0, s.light_fill_color),
        ("Rim", (0, s.light_distance, s.light_height), s.light_rim if s.light_use_rim else 0, s.light_rim_color),
    ):
        if factor == 0 and name != "Key":
            continue
        offset = Matrix.Rotation(s.light_angle, 3, 'Z') @ Vector(offset)
        data = bpy.data.lights.new("ra1nyxin " + name, s.light_type)
        data.energy, data.color = s.light_power * factor, color
        if s.light_type == 'AREA':
            data.shape, data.size = 'DISK', s.light_size
        else:
            data.shadow_soft_size = s.light_size / 2
            if s.light_type == 'SPOT':
                data.spot_size, data.spot_blend = s.light_spot_size, s.light_spot_blend
        obj = bpy.data.objects.new("ra1nyxin " + name, data)
        coll.objects.link(obj)
        obj.location = target + Vector(offset)
        obj.rotation_euler = (target - obj.location).to_track_quat('-Z', 'Y').to_euler()


class RM_OT_generate(bpy.types.Operator):
    bl_idname = "ra1nyxin_menu.generate"
    bl_label = "生成"
    bl_description = "根据当前参数生成新的场景元素"
    bl_options = {'REGISTER', 'UNDO'}

    @classmethod
    def poll(cls, context):
        return context.scene is not None and context.mode == 'OBJECT'

    def execute(self, context):
        s = context.scene.ra1nyxin_menu
        try:
            if s.section == 'SKY':
                generate_sky(context, s)
            elif s.section == 'GROUND':
                generate_ground(context, s)
            elif s.section == 'FOG':
                generate_fog(context, s)
            elif s.section == 'RAIN':
                generate_rain(context, s)
            elif s.section == 'LIGHT':
                generate_light(context, s)
            else:
                placed = scatter(context, s, 'tree' if s.section == 'TREE' else 'grass')
                requested = s.tree_count if s.section == 'TREE' else s.grass_count
                self.report({'WARNING'} if placed < requested else {'INFO'}, f"已放置 {placed}/{requested} 个实例")
                return {'FINISHED'}
        except (ValueError, RuntimeError) as exc:
            self.report({'ERROR'}, str(exc))
            return {'CANCELLED'}
        self.report({'INFO'}, "生成完成")
        return {'FINISHED'}


FIELDS = {
    'SKY': ("sky_elevation", "sky_rotation", "sky_strength", "sky_size", "sky_intensity", "sky_air", "sky_dust", "sky_ozone", "sky_sun_disc", "sky_altitude", "sky_clouds", "sky_cloud_scale", "sky_cloud_coverage", "sky_cloud_opacity", "sky_cloud_color"),
    'GROUND': ("ground_type", "ground_center", "ground_size", "ground_rectangular", "ground_y_size", "ground_resolution", "ground_ridge", "ground_crater_depth", "ground_height", "ground_scale", "ground_detail", "ground_roughness", "ground_seed", "ground_base", "ground_falloff", "ground_smooth", "ground_color"),
    'FOG': ("fog_size", "fog_center", "fog_height", "fog_falloff", "fog_density", "fog_color", "fog_anisotropy", "fog_noise", "fog_noise_scale", "fog_noise_detail", "fog_noise_roughness", "fog_noise_distortion"),
    'RAIN': ("rain_count", "rain_size", "rain_center", "rain_height", "rain_length", "rain_width", "rain_speed", "rain_speed_variation", "rain_roughness", "rain_wind", "rain_direction", "rain_variation", "rain_seed", "rain_color"),
    'LIGHT': ("light_target", "light_type", "light_spot_size", "light_spot_blend", "light_power", "light_fill", "light_rim", "light_distance", "light_height", "light_size", "light_angle", "light_color", "light_use_fill", "light_fill_color", "light_use_rim", "light_rim_color"),
    'TREE': ("tree_type", "tree_fronds", "tree_droop", "tree_count", "tree_spacing", "tree_seed", "tree_height", "tree_trunk_radius", "tree_crown_radius", "tree_layers", "tree_scale_min", "tree_scale_max", "tree_slope", "tree_align", "tree_min_height", "tree_max_height", "tree_bark", "tree_leaf"),
    'GRASS': ("grass_count", "grass_spacing", "grass_seed", "grass_segments", "grass_tip", "grass_height", "grass_width", "grass_bend", "grass_blades", "grass_scale_min", "grass_scale_max", "grass_slope", "grass_align", "grass_min_height", "grass_max_height", "grass_color"),
}


class RM_PT_panel(bpy.types.Panel):
    bl_label = "ra1nyxinMenu"
    bl_idname = "RM_PT_panel"
    bl_space_type = 'VIEW_3D'
    bl_region_type = 'UI'
    bl_category = "ra1nyxin"

    def draw(self, context):
        layout = self.layout
        s = context.scene.ra1nyxin_menu
        layout.prop(s, "section", text="")
        if s.section in {'TREE', 'GRASS'}:
            layout.label(text="先选中散布用的网格表面", icon='INFO')
        box = layout.box()
        for field in FIELDS[s.section]:
            if field.startswith("sky_cloud_") and not s.sky_clouds:
                continue
            if field == "ground_y_size" and not s.ground_rectangular:
                continue
            if field == "ground_ridge" and s.ground_type != 'DUNES':
                continue
            if field == "ground_crater_depth" and s.ground_type != 'CRATER':
                continue
            if field.startswith("light_spot_") and s.light_type != 'SPOT':
                continue
            if field in {"tree_fronds", "tree_droop"} and s.tree_type != 'PALM':
                continue
            if field == "tree_layers" and s.tree_type != 'PINE':
                continue
            box.prop(s, field)
        layout.operator("ra1nyxin_menu.generate", text="生成 " + dict((x[0], x[1]) for x in [('SKY','天空'),('GROUND','地面'),('FOG','体积雾'),('RAIN','下雨'),('LIGHT','光影'),('TREE','树林'),('GRASS','草地')])[s.section], icon='ADD')


classes = (RM_Settings, RM_OT_generate, RM_PT_panel)


def register():
    for cls in classes:
        bpy.utils.register_class(cls)
    bpy.types.Scene.ra1nyxin_menu = PointerProperty(type=RM_Settings)


def unregister():
    del bpy.types.Scene.ra1nyxin_menu
    for cls in reversed(classes):
        bpy.utils.unregister_class(cls)


if __name__ == "__main__":
    register()

