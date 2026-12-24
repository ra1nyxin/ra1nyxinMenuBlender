"""Scene geometry and environment generators."""
import base64
import json
import math
import os
import random
import re
import tempfile
import threading
import time
import urllib.error
import urllib.parse
import urllib.request

import bpy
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
    c = bpy.data.collections.new(name)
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


def generate_cloud(context, s):
    # The ellipsoid falloff confines the noisy volume to a cloud-shaped envelope.
    sx, sy, sz = (v / 2 for v in s.cloud_size)
    verts = [(x, y, z) for z in (-sz, sz) for y in (-sy, sy) for x in (-sx, sx)]
    faces = [(0, 2, 3, 1), (4, 5, 7, 6), (0, 1, 5, 4), (2, 6, 7, 3), (0, 4, 6, 2), (1, 3, 7, 5)]
    mat = bpy.data.materials.new("Cloud Volume")
    mat.use_nodes = True
    nodes, links = mat.node_tree.nodes, mat.node_tree.links
    nodes.clear()
    output = nodes.new("ShaderNodeOutputMaterial")
    volume = nodes.new("ShaderNodeVolumePrincipled")
    volume.inputs["Color"].default_value = (*s.cloud_color, 1)
    volume.inputs["Anisotropy"].default_value = s.cloud_anisotropy
    coord = nodes.new("ShaderNodeTexCoord")
    distance = nodes.new("ShaderNodeVectorMath")
    distance.operation = 'DISTANCE'
    distance.inputs[1].default_value = (0.5, 0.5, 0.5)
    links.new(coord.outputs["Generated"], distance.inputs[0])
    envelope = nodes.new("ShaderNodeMapRange")
    envelope.clamp = True
    envelope.inputs["From Min"].default_value = 0.0
    envelope.inputs["From Max"].default_value = 0.5
    envelope.inputs["To Min"].default_value = 1.0
    envelope.inputs["To Max"].default_value = 0.0
    links.new(distance.outputs["Value"], envelope.inputs["Value"])
    tex = nodes.new("ShaderNodeTexNoise")
    tex.inputs["Scale"].default_value = s.cloud_scale
    tex.inputs["Detail"].default_value = s.cloud_detail
    tex.inputs["Distortion"].default_value = s.cloud_distortion
    # Seed offsets the coordinates while preserving deterministic results.
    offset = nodes.new("ShaderNodeVectorMath")
    offset.operation = 'ADD'
    rng = random.Random(s.cloud_seed)
    offset.inputs[1].default_value = tuple(rng.uniform(-100, 100) for _ in range(3))
    links.new(coord.outputs["Generated"], offset.inputs[0])
    links.new(offset.outputs["Vector"], tex.inputs["Vector"])
    shape = nodes.new("ShaderNodeMath")
    shape.operation = 'MULTIPLY'
    links.new(tex.outputs["Fac"], shape.inputs[0])
    links.new(envelope.outputs["Result"], shape.inputs[1])
    threshold = nodes.new("ShaderNodeMapRange")
    threshold.clamp = True
    threshold.inputs["From Min"].default_value = s.cloud_threshold
    threshold.inputs["From Max"].default_value = s.cloud_threshold + s.cloud_edge
    threshold.inputs["To Max"].default_value = s.cloud_density
    links.new(shape.outputs[0], threshold.inputs["Value"])
    links.new(threshold.outputs["Result"], volume.inputs["Density"])
    links.new(volume.outputs["Volume"], output.inputs["Volume"])
    obj = mesh_object("Cloud", verts, faces, collection(context, "云"), [mat])
    obj.location = s.cloud_center
    obj.display_type = 'WIRE'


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




"""Minecraft skin model import."""
import os

import bpy
from bpy.props import StringProperty
from bpy_extras.io_utils import ImportHelper



def _skin_material(image, overlay):
    mat = bpy.data.materials.new("MC 皮肤外层" if overlay else "MC 皮肤")
    mat.use_nodes = True
    nodes, links = mat.node_tree.nodes, mat.node_tree.links
    nodes.clear()
    output = nodes.new('ShaderNodeOutputMaterial')
    bsdf = nodes.new('ShaderNodeBsdfPrincipled')
    texture = nodes.new('ShaderNodeTexImage')
    texture.image = image
    texture.interpolation = 'Closest'
    texture.extension = 'EXTEND'
    bsdf.inputs['Roughness'].default_value = 0.8
    links.new(texture.outputs['Color'], bsdf.inputs['Base Color'])
    if overlay:
        links.new(texture.outputs['Alpha'], bsdf.inputs['Alpha'])
        if hasattr(mat, 'surface_render_method'):
            mat.surface_render_method = 'DITHERED'
        elif hasattr(mat, 'blend_method'):
            mat.blend_method = 'HASHED'
    links.new(bsdf.outputs['BSDF'], output.inputs['Surface'])
    return mat


def _cuboid(verts, faces, uvs, material_indices, bounds, atlas, image_height, overlay=False, mirror=False):
    """Append a box and map the standard Minecraft cuboid skin net."""
    x0, x1, y0, y1, z0, z1 = bounds
    u, v, w, h, d = atlas
    start = len(verts)
    verts.extend([(x0,y0,z0), (x1,y0,z0), (x1,y1,z0), (x0,y1,z0),
                  (x0,y0,z1), (x1,y0,z1), (x1,y1,z1), (x0,y1,z1)])
    # Face order follows bottom-left, bottom-right, top-right, top-left as seen from outside.
    faces.extend([tuple(start+i for i in face) for face in
                  ((0,1,5,4), (1,2,6,5), (2,3,7,6), (3,0,4,7),
                   (4,5,6,7), (3,2,1,0))])
    rectangles = [
        (u+d, v+d, w, h),       # front (-Y)
        (u+d+w, v+d, d, h),     # left side (+X)
        (u+d+w+d, v+d, w, h),   # back (+Y)
        (u, v+d, d, h),         # right side (-X)
        (u+d, v, w, d),         # top
        (u+d+w, v, w, d),       # bottom
    ]
    if mirror:
        rectangles[1], rectangles[3] = rectangles[3], rectangles[1]
    for rx, ry, rw, rh in rectangles:
        left, right = rx / 64, (rx+rw) / 64
        top, bottom = 1-ry/image_height, 1-(ry+rh)/image_height
        if mirror:
            left, right = right, left
        uvs.extend([(left,bottom),(right,bottom),(right,top),(left,top)])
        material_indices.append(1 if overlay else 0)


def import_character(context, filepath, arm_type, pack_image, pixel_size, cape_path=None):
    path = bpy.path.abspath(filepath)
    if not os.path.isfile(path) or not path.lower().endswith('.png'):
        raise ValueError("请选择存在的 PNG 皮肤文件")
    image = bpy.data.images.load(path, check_existing=False)
    width, height = image.size
    if width != 64 or height not in (32, 64):
        bpy.data.images.remove(image)
        raise ValueError("皮肤尺寸必须为 64×64 或 64×32 像素")
    if height == 32 and arm_type == 'SLIM':
        bpy.data.images.remove(image)
        raise ValueError("64×32 旧版皮肤只支持粗手臂")
    cape_image = None
    if cape_path:
        try:
            cape_image = bpy.data.images.load(bpy.path.abspath(cape_path), check_existing=False)
        except (RuntimeError, OSError):
            bpy.data.images.remove(image)
            raise
        if tuple(cape_image.size) != (64, 32):
            bpy.data.images.remove(cape_image)
            bpy.data.images.remove(image)
            raise ValueError("披风贴图必须为 64×32 像素")
    if pack_image:
        image.pack()
        if cape_image:
            cape_image.pack()
    base_mat = _skin_material(image, False)
    overlay_mat = _skin_material(image, True)
    coll = collection(context, "MC人物")
    modern = height == 64
    arm = 3 if arm_type == 'SLIM' else 4

    # Origins are at the waist, neck, shoulders and hip joints, in pixel units.
    parts = [
        ("身体", (0,0,12), (-4,4,-2,2,0,12), (16,16,8,12,4), (16,32,8,12,4), False),
        ("头", (0,0,24), (-4,4,-4,4,0,8), (0,0,8,8,8), (32,0,8,8,8), False),
        ("右臂", (-4,0,22), (-arm,0,-2,2,-10,2), (40,16,arm,12,4), (40,32,arm,12,4), False),
        ("左臂", (4,0,22), (0,arm,-2,2,-10,2), (32,48,arm,12,4) if modern else (40,16,arm,12,4), (48,48,arm,12,4), not modern),
        ("右腿", (-2,0,12), (-2,2,-2,2,-12,0), (0,16,4,12,4), (0,32,4,12,4), False),
        ("左腿", (2,0,12), (-2,2,-2,2,-12,0), (16,48,4,12,4) if modern else (0,16,4,12,4), (0,48,4,12,4), not modern),
    ]
    objs = []
    for name, pivot, bounds, base_atlas, outer_atlas, mirrored in parts:
        verts, faces, uv_coords, indices = [], [], [], []
        _cuboid(verts, faces, uv_coords, indices, bounds, base_atlas, height, mirror=mirrored)
        if modern or name == "头":
            extra = 0.5 if name == "头" else 0.25
            x0,x1,y0,y1,z0,z1 = bounds
            expanded = (x0-extra,x1+extra,y0-extra,y1+extra,z0-extra,z1+extra)
            _cuboid(verts, faces, uv_coords, indices, expanded, outer_atlas, height, overlay=True)
        mesh = bpy.data.meshes.new("MC " + name)
        mesh.from_pydata([tuple(c * pixel_size for c in vert) for vert in verts], [], faces)
        mesh.update()
        mesh.materials.append(base_mat)
        mesh.materials.append(overlay_mat)
        uv = mesh.uv_layers.new(name="Skin UV")
        for polygon, index in zip(mesh.polygons, indices):
            polygon.material_index = index
        for loop, coord in zip(uv.data, uv_coords):
            loop.uv = coord
        obj = bpy.data.objects.new("MC " + name, mesh)
        coll.objects.link(obj)
        obj.location = tuple(c * pixel_size for c in pivot)
        objs.append(obj)
    if cape_image:
        cape_mat = _skin_material(cape_image, False)
        cape_verts, cape_faces, cape_uvs, cape_indices = [], [], [], []
        _cuboid(cape_verts, cape_faces, cape_uvs, cape_indices,
                (-5, 5, 2, 3, -16, 0), (0, 1, 10, 16, 1), 32)
        # Minecraft's visible cape design faces the back (+Y) of the character.
        cape_uvs[0:4], cape_uvs[8:12] = cape_uvs[8:12], cape_uvs[0:4]
        cape_mesh = bpy.data.meshes.new("MC 披风")
        cape_mesh.from_pydata([tuple(c * pixel_size for c in vert) for vert in cape_verts], [], cape_faces)
        cape_mesh.update()
        cape_mesh.materials.append(cape_mat)
        uv = cape_mesh.uv_layers.new(name="Cape UV")
        for loop, coord in zip(uv.data, cape_uvs):
            loop.uv = coord
        cape = bpy.data.objects.new("MC 披风", cape_mesh)
        coll.objects.link(cape)
        cape.location = (0, 0, 24 * pixel_size)
        objs.append(cape)

    body = objs[0]
    cursor = context.scene.cursor.location.copy()
    body.location += cursor
    for obj in objs[1:]:
        obj.parent = body
        obj.location = obj.location - (body.location - cursor)
    for selected in context.selected_objects:
        selected.select_set(False)
    body.select_set(True)
    context.view_layer.objects.active = body
    return objs


class RM_OT_import_mc(bpy.types.Operator, ImportHelper):
    bl_idname = "ra1nyxin_menu.import_mc"
    bl_label = "选择皮肤并导入人物"
    bl_description = "导入本地 Minecraft 皮肤并创建可摆动作的双层人物"
    bl_options = {'REGISTER', 'UNDO'}

    filename_ext = ".png"
    filter_glob: StringProperty(default="*.png", options={'HIDDEN'})

    @classmethod
    def poll(cls, context):
        return context.scene is not None and context.mode == 'OBJECT'

    def execute(self, context):
        settings = context.scene.ra1nyxin_menu
        try:
            import_character(context, self.filepath, settings.mc_arm, settings.mc_pack, settings.mc_pixel_size)
        except (ValueError, RuntimeError, OSError) as exc:
            self.report({'ERROR'}, str(exc))
            return {'CANCELLED'}
        self.report({'INFO'}, "MC 人物导入完成")
        return {'FINISHED'}



def fetch_java_profile(username, timeout=12):
    """Resolve a Java username and retrieve its public skin/cape textures."""
    username = username.strip()
    if not re.fullmatch(r"[A-Za-z0-9_]{3,16}", username):
        raise ValueError("Java 游戏名必须为 3–16 位字母、数字或下划线")
    headers = {"User-Agent": "ra1nyxinMenu/0.8.0 (Blender addon)"}

    def request_with_retries(open_request, limit):
        for attempt in range(3):
            try:
                with open_request() as response:
                    data = response.read(limit + 1)
                    if len(data) > limit:
                        raise ValueError("服务器响应超出大小限制")
                    return data
            except urllib.error.HTTPError as exc:
                if exc.code not in (408, 429, 500, 502, 503, 504) or attempt == 2:
                    raise
            except (urllib.error.URLError, TimeoutError, OSError):
                if attempt == 2:
                    raise
            time.sleep(0.4 * (attempt + 1))

    def get_json(url, not_found_message):
        request = urllib.request.Request(url, headers=headers)
        try:
            raw = request_with_retries(lambda: urllib.request.urlopen(request, timeout=timeout), 1024 * 1024)
            return json.loads(raw.decode("utf-8"))
        except urllib.error.HTTPError as exc:
            if exc.code == 404:
                raise ValueError(not_found_message) from exc
            if exc.code == 429:
                raise RuntimeError("Mojang 接口请求过于频繁，请稍后再试") from exc
            raise RuntimeError(f"Mojang 接口返回 HTTP {exc.code}") from exc
        except urllib.error.URLError as exc:
            raise RuntimeError(f"连接 Mojang 接口失败：{exc.reason}") from exc
        except (TimeoutError, OSError) as exc:
            raise RuntimeError(f"连接 Mojang 接口失败：{exc}") from exc

    encoded_name = urllib.parse.quote(username, safe="")
    profile = get_json(
        f"https://api.mojang.com/users/profiles/minecraft/{encoded_name}",
        "没有找到这个 Java 版正版游戏名",
    )
    uuid = profile.get("id", "")
    if not re.fullmatch(r"[0-9a-fA-F]{32}", uuid):
        raise RuntimeError("Mojang 返回的 UUID 格式无效")
    session = get_json(
        f"https://sessionserver.mojang.com/session/minecraft/profile/{uuid}?unsigned=false",
        "无法读取这个账号的公开皮肤资料",
    )
    properties = session.get("properties", [])
    encoded = next((item.get("value") for item in properties if item.get("name") == "textures"), None)
    if not encoded:
        raise ValueError("这个账号没有公开的皮肤资料")
    try:
        texture_data = json.loads(base64.b64decode(encoded, validate=True).decode("utf-8"))
        textures = texture_data.get("textures", {})
        skin_url = textures.get("SKIN", {}).get("url")
        cape_url = textures.get("CAPE", {}).get("url")
        if not skin_url:
            raise ValueError("该账号没有自定义皮肤，暂不支持自动生成默认皮肤")
        def official_url(url):
            parsed = urllib.parse.urlparse(url)
            if parsed.scheme not in ("http", "https") or parsed.hostname != "textures.minecraft.net" or parsed.port is not None or not re.fullmatch(r"/texture/[a-fA-F0-9]+", parsed.path) or parsed.query or parsed.fragment:
                raise ValueError("Mojang 返回了无效的贴图地址")
            return "https://textures.minecraft.net" + parsed.path
        skin_url = official_url(skin_url)
        if cape_url:
            cape_url = official_url(cape_url)
    except (ValueError, KeyError, TypeError, json.JSONDecodeError) as exc:
        if isinstance(exc, ValueError) and str(exc) == "账号没有可用的公开皮肤":
            raise
        raise RuntimeError("无法解析 Mojang 返回的皮肤资料") from exc

    def download(url, label):
        class NoRedirect(urllib.request.HTTPRedirectHandler):
            def redirect_request(self, req, fp, code, msg, headers, newurl):
                raise RuntimeError("贴图下载不支持重定向")
        request = urllib.request.Request(url, headers=headers)
        try:
            data = request_with_retries(lambda: urllib.request.build_opener(NoRedirect).open(request, timeout=timeout), 2 * 1024 * 1024)
        except (urllib.error.URLError, TimeoutError, OSError) as exc:
            raise RuntimeError(f"下载{label}失败：{exc}") from exc
        if len(data) > 2 * 1024 * 1024:
            raise ValueError(f"{label}图片超过 2 MB")
        if not data.startswith(b"\x89PNG\r\n\x1a\n"):
            raise ValueError(f"{label}不是有效 PNG 图片")
        return data

    return {
        "username": session.get("name", profile.get("name", username)),
        "uuid": uuid,
        "skin": download(skin_url, "皮肤"),
        "cape": download(cape_url, "披风") if cape_url else None,
    }


class RM_OT_import_java(bpy.types.Operator):
    bl_idname = "ra1nyxin_menu.import_java"
    bl_label = "从 Mojang 获取并导入"
    bl_description = "通过官方 Java 版正版账号接口获取皮肤与披风"
    bl_options = {'REGISTER', 'UNDO'}

    username: StringProperty(name="Java 正版游戏名")

    def invoke(self, context, event):
        settings = context.scene.ra1nyxin_menu
        if not settings.mc_username.strip():
            self.report({'ERROR'}, "请先输入 Java 版正版游戏名")
            return {'CANCELLED'}
        self._username = settings.mc_username.strip()
        self._arm = settings.mc_arm
        self._pixel_size = settings.mc_pixel_size
        self._state = {"done": threading.Event(), "result": None, "error": None}
        state = self._state
        username = self._username

        def worker():
            try:
                state["result"] = fetch_java_profile(username)
            except Exception as exc:
                state["error"] = str(exc)
            finally:
                state["done"].set()

        threading.Thread(target=worker, name="ra1nyxin Mojang lookup", daemon=True).start()
        self._timer = context.window_manager.event_timer_add(0.1, window=context.window)
        context.window_manager.modal_handler_add(self)
        self.report({'INFO'}, f"正在查询 {self._username} 的 Java 版皮肤…")
        return {'RUNNING_MODAL'}

    def _finish(self, context):
        if getattr(self, "_timer", None):
            context.window_manager.event_timer_remove(self._timer)
            self._timer = None

    def modal(self, context, event):
        if event.type == 'ESC':
            self._finish(context)
            self.report({'INFO'}, "已取消查询")
            return {'CANCELLED'}
        if event.type != 'TIMER' or not self._state["done"].is_set():
            return {'PASS_THROUGH'}
        self._finish(context)
        if self._state["error"]:
            self.report({'ERROR'}, self._state["error"])
            return {'CANCELLED'}
        result = self._state["result"]
        try:
            with tempfile.TemporaryDirectory(prefix="ra1nyxin_mc_") as folder:
                skin_path = os.path.join(folder, "skin.png")
                with open(skin_path, "wb") as stream:
                    stream.write(result["skin"])
                cape_path = None
                if result["cape"]:
                    cape_path = os.path.join(folder, "cape.png")
                    with open(cape_path, "wb") as stream:
                        stream.write(result["cape"])
                import_character(
                    context, skin_path, self._arm, True, self._pixel_size, cape_path
                )
        except (ValueError, RuntimeError, OSError) as exc:
            self.report({'ERROR'}, str(exc))
            return {'CANCELLED'}
        cape_message = "（含披风）" if result["cape"] else "（该账号没有公开披风）"
        self.report({'INFO'}, f"{result['username']} 导入完成 {cape_message}")
        return {'FINISHED'}
