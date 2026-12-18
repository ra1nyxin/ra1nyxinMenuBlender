"""Presets, animated dust and material replacement."""
import math
import random

import bpy
from .generators import collection, material, mesh_object

PRESETS = {
    'CLOUD': {
        'CUMULUS': ("积云", dict(cloud_size=(16, 12, 6), cloud_density=0.8, cloud_scale=3.5, cloud_detail=5, cloud_threshold=0.15, cloud_edge=0.18, cloud_distortion=0.25, cloud_color=(0.95, 0.97, 1))),
        'WISPY': ("薄云", dict(cloud_size=(30, 18, 3), cloud_density=0.25, cloud_scale=5, cloud_detail=4, cloud_threshold=0.19, cloud_edge=0.25, cloud_distortion=0.6, cloud_color=(0.95, 0.97, 1))),
        'STORM': ("乌云", dict(cloud_size=(28, 24, 9), cloud_density=1.6, cloud_scale=2.8, cloud_detail=6, cloud_threshold=0.12, cloud_edge=0.2, cloud_distortion=0.35, cloud_color=(0.55, 0.59, 0.65))),
        'SUNSET': ("晚霞云", dict(cloud_size=(22, 16, 5), cloud_density=0.7, cloud_scale=3.5, cloud_detail=5, cloud_threshold=0.14, cloud_edge=0.2, cloud_distortion=0.35, cloud_color=(1, 0.7, 0.5))),
    },
    'FOG': {
        'MIST': ("薄雾", dict(fog_density=0.015, fog_noise=0.25, fog_falloff=0.5, fog_anisotropy=0.2, fog_color=(0.83, 0.87, 0.92))),
        'DENSE': ("浓雾", dict(fog_density=0.12, fog_noise=0.55, fog_falloff=0.1, fog_anisotropy=0.1, fog_color=(0.68, 0.72, 0.75))),
        'GROUND': ("贴地雾", dict(fog_density=0.07, fog_noise=0.4, fog_falloff=0.95, fog_anisotropy=0.4, fog_size=(40, 40, 4), fog_height=2, fog_color=(0.8, 0.85, 0.9))),
        'WARM': ("暖色薄雾", dict(fog_density=0.035, fog_noise=0.3, fog_falloff=0.6, fog_anisotropy=0.45, fog_color=(0.95, 0.72, 0.48))),
    },
    'RAIN': {
        'DRIZZLE': ("毛毛雨", dict(rain_count=1200, rain_length=0.25, rain_width=0.008, rain_speed=0.2, rain_variation=0.4, rain_wind=0.08, rain_speed_variation=0.25)),
        'RAIN': ("普通雨", dict(rain_count=2500, rain_length=0.7, rain_width=0.015, rain_speed=0.5, rain_variation=0.35, rain_wind=0.15, rain_speed_variation=0.2)),
        'HEAVY': ("大雨", dict(rain_count=8000, rain_length=1.4, rain_width=0.025, rain_speed=1.0, rain_variation=0.5, rain_wind=0.25, rain_speed_variation=0.35)),
        'STORM': ("风暴", dict(rain_count=12000, rain_length=1.8, rain_width=0.03, rain_speed=1.4, rain_variation=0.6, rain_wind=0.8, rain_speed_variation=0.5)),
    },
    'GRASS': {
        'LAWN': ("草坪", dict(grass_count=2000, grass_height=0.25, grass_width=0.09, grass_bend=0.02, grass_blades=4, grass_scale_min=0.8, grass_scale_max=1.1, grass_color=(0.08, 0.28, 0.04))),
        'MEADOW': ("草甸", dict(grass_count=1500, grass_height=0.7, grass_width=0.15, grass_bend=0.1, grass_blades=3, grass_scale_min=0.6, grass_scale_max=1.4, grass_color=(0.09, 0.28, 0.05))),
        'WILD': ("野草", dict(grass_count=1000, grass_height=1.3, grass_width=0.2, grass_bend=0.4, grass_blades=4, grass_scale_min=0.5, grass_scale_max=1.5, grass_color=(0.18, 0.3, 0.06))),
        'DRY': ("枯草", dict(grass_count=900, grass_height=0.8, grass_width=0.12, grass_bend=0.3, grass_blades=3, grass_scale_min=0.5, grass_scale_max=1.4, grass_color=(0.38, 0.27, 0.08))),
    },
    'DUST': {
        'SUNBEAM': ("阳光浮尘", dict(dust_count=1200, dust_radius=0.009, dust_variation=0.7, dust_speed=0.6, dust_drift=0.16, dust_color=(0.8, 0.7, 0.52), dust_emission=0.0)),
        'FINE': ("细粉尘", dict(dust_count=3500, dust_radius=0.004, dust_variation=0.6, dust_speed=0.3, dust_drift=0.08, dust_color=(0.65, 0.62, 0.55), dust_emission=0.0)),
        'DEBRIS': ("漂浮颗粒", dict(dust_count=700, dust_radius=0.025, dust_variation=0.8, dust_speed=1.0, dust_drift=0.35, dust_color=(0.45, 0.4, 0.32), dust_emission=0.0)),
        'SPARKLE': ("微光颗粒", dict(dust_count=900, dust_radius=0.012, dust_variation=0.7, dust_speed=0.5, dust_drift=0.2, dust_color=(1.0, 0.7, 0.3), dust_emission=0.7)),
    },
}

# Restore all preset-controlled settings on each application, independent of the previous preset.
PRESET_DEFAULTS = {
    'CLOUD': dict(cloud_size=(16, 12, 6), cloud_density=0.8, cloud_scale=3.5, cloud_detail=5, cloud_threshold=0.15, cloud_edge=0.18, cloud_distortion=0.25, cloud_color=(0.95, 0.97, 1), cloud_anisotropy=0.2),
    'FOG': dict(fog_size=(40, 40, 12), fog_height=4, fog_density=0.03, fog_color=(0.8, 0.85, 0.9),
                fog_anisotropy=0.2, fog_noise=0.35, fog_falloff=0, fog_noise_scale=1,
                fog_noise_detail=2, fog_noise_roughness=0.5, fog_noise_distortion=0),
    'RAIN': dict(rain_count=1500, rain_length=0.7, rain_width=0.015, rain_speed=0.5,
                 rain_wind=0.15, rain_variation=0.35, rain_speed_variation=0, rain_roughness=0.15),
    'GRASS': dict(grass_count=1500, grass_height=0.7, grass_width=0.15, grass_bend=0.1,
                  grass_blades=3, grass_segments=3, grass_tip=0.12, grass_scale_min=0.6,
                  grass_scale_max=1.4, grass_color=(0.09, 0.28, 0.05)),
    'DUST': dict(dust_count=1200, dust_radius=0.009, dust_variation=0.7, dust_speed=0.6,
                 dust_drift=0.16, dust_color=(0.8, 0.7, 0.52), dust_emission=0),
}

# label, base color, metallic, roughness, transmission, IOR, pattern
MATERIALS = {
    'STEEL': ("不锈钢", (0.55, 0.58, 0.62), 1, 0.22, 0, 1.45, 'NONE'),
    'BRUSHED': ("拉丝金属", (0.55, 0.58, 0.62), 1, 0.35, 0, 1.45, 'BRUSH'),
    'GOLD': ("黄金", (0.83, 0.55, 0.15), 1, 0.18, 0, 1.45, 'NONE'),
    'COPPER': ("铜", (0.72, 0.32, 0.16), 1, 0.24, 0, 1.45, 'NONE'),
    'ALUMINUM': ("铝", (0.7, 0.72, 0.73), 1, 0.3, 0, 1.45, 'NONE'),
    'IRON': ("粗糙铁", (0.17, 0.18, 0.19), 1, 0.55, 0, 1.45, 'NOISE'),
    'GLASS': ("透明玻璃", (1, 1, 1), 0, 0.03, 1, 1.45, 'NONE'),
    'FROSTED': ("磨砂玻璃", (0.92, 0.96, 1), 0, 0.35, 1, 1.45, 'NONE'),
    'TINTED': ("染色玻璃", (0.18, 0.55, 0.72), 0, 0.04, 1, 1.45, 'NONE'),
    'MIRROR': ("镜子", (0.95, 0.95, 0.95), 1, 0, 0, 1.45, 'NONE'),
    'TILE': ("瓷砖", (0.8, 0.82, 0.8), 0, 0.22, 0, 1.45, 'TILE'),
    'CERAMIC': ("陶瓷", (0.83, 0.8, 0.72), 0, 0.25, 0, 1.45, 'NONE'),
    'PLASTIC': ("塑料", (0.12, 0.28, 0.55), 0, 0.32, 0, 1.45, 'NONE'),
    'RUBBER': ("橡胶", (0.04, 0.04, 0.04), 0, 0.75, 0, 1.45, 'NONE'),
    'WOOD': ("木纹", (0.36, 0.17, 0.06), 0, 0.48, 0, 1.45, 'WOOD'),
    'STONE': ("石材", (0.35, 0.34, 0.32), 0, 0.75, 0, 1.45, 'NOISE'),
    'CONCRETE': ("混凝土", (0.43, 0.43, 0.41), 0, 0.85, 0, 1.45, 'NOISE'),
    'OAK': ("橡木", (0.48, 0.27, 0.11), 0, 0.5, 0, 1.45, 'WOOD'),
    'WALNUT': ("胡桃木", (0.22, 0.08, 0.03), 0, 0.42, 0, 1.45, 'WOOD'),
    'VELVET': ("天鹅绒", (0.35, 0.025, 0.055), 0, 0.8, 0, 1.45, 'NOISE'),
    'PLUSH': ("毛绒", (0.75, 0.55, 0.43), 0, 0.85, 0, 1.45, 'NOISE'),
    'CREAM': ("奶油", (0.95, 0.78, 0.5), 0, 0.42, 0, 1.4, 'NOISE'),
    'EMISSION': ("发光", (1.0, 0.45, 0.08), 0, 0.3, 0, 1.45, 'NONE'),
    'NEON': ("霓虹", (0.05, 0.5, 1.0), 0, 0.25, 0, 1.45, 'NONE'),
    'WAX': ("蜡", (0.9, 0.8, 0.55), 0, 0.48, 0, 1.44, 'NONE'),
    'SKIN': ("皮肤", (0.62, 0.3, 0.2), 0, 0.5, 0, 1.4, 'NOISE'),
    'LEATHER': ("皮革", (0.16, 0.055, 0.025), 0, 0.55, 0, 1.45, 'NOISE'),
    'SNOW': ("雪", (0.86, 0.93, 1.0), 0, 0.8, 0, 1.31, 'NOISE'),
    'MARBLE': ("大理石", (0.78, 0.78, 0.74), 0, 0.24, 0, 1.45, 'NOISE'),
    'FABRIC': ("布料", (0.13, 0.24, 0.38), 0, 0.8, 0, 1.45, 'NOISE'),
}

MATERIAL_EXTRAS = {
    'WOOD': dict(mat_geometry=True, mat_geometry_strength=0.025, mat_geometry_levels=2, mat_bump=0.35),
    'OAK': dict(mat_geometry=True, mat_geometry_strength=0.02, mat_geometry_levels=2, mat_bump=0.35),
    'WALNUT': dict(mat_geometry=True, mat_geometry_strength=0.018, mat_geometry_levels=2, mat_bump=0.3),
    'PLUSH': dict(mat_sheen=1.0, mat_scale=90, mat_bump=0.35),
    'VELVET': dict(mat_sheen=0.9, mat_scale=80, mat_bump=0.12),
    'FABRIC': dict(mat_sheen=0.5, mat_scale=80, mat_bump=0.25),
    'CREAM': dict(mat_subsurface=0.35, mat_scale=5, mat_bump=0.15),
    'WAX': dict(mat_subsurface=0.45),
    'SKIN': dict(mat_subsurface=0.3, mat_scale=40, mat_bump=0.15),
    'SNOW': dict(mat_subsurface=0.2, mat_scale=45, mat_bump=0.3),
    'LEATHER': dict(mat_scale=45, mat_bump=0.3),
    'EMISSION': dict(mat_emission=4),
    'NEON': dict(mat_emission=8),
}

def apply_preset(settings):
    if settings.section == 'MATERIAL':
        _, color, metal, rough, trans, ior, pattern = MATERIALS[settings.material_preset]
        settings.mat_color, settings.mat_metallic = color, metal
        settings.mat_roughness, settings.mat_transmission, settings.mat_ior = rough, trans, ior
        settings.mat_pattern = pattern
        settings.mat_sheen = settings.mat_subsurface = settings.mat_emission = 0
        settings.mat_geometry = False
        settings.mat_geometry_strength, settings.mat_geometry_levels = 0.025, 2
        settings.mat_scale, settings.mat_bump = 5, 0.15
        for field, value in MATERIAL_EXTRAS.get(settings.material_preset, {}).items():
            setattr(settings, field, value)
        return
    key = getattr(settings, settings.section.lower() + "_preset")
    values = PRESET_DEFAULTS[settings.section] | PRESETS[settings.section][key][1]
    for field, value in values.items():
        setattr(settings, field, value)


def make_dust(context, s):
    rng = random.Random(s.dust_seed)
    verts, faces, phases = [], [], []
    sx, sy, sz = s.dust_size
    # Each low-poly particle shares one random phase across all six vertices.
    for _ in range(s.dust_count):
        x, y, z = rng.uniform(-sx/2, sx/2), rng.uniform(-sy/2, sy/2), rng.uniform(-sz/2, sz/2)
        radius = s.dust_radius * rng.uniform(1-s.dust_variation, 1+s.dust_variation)
        phase = rng.uniform(0, 2 * math.pi)
        k = len(verts)
        verts.extend([(x+radius,y,z),(x-radius,y,z),(x,y+radius,z),(x,y-radius,z),(x,y,z+radius),(x,y,z-radius)])
        faces.extend([(k,k+2,k+4),(k+2,k+1,k+4),(k+1,k+3,k+4),(k+3,k,k+4),
                      (k+2,k,k+5),(k+1,k+2,k+5),(k+3,k+1,k+5),(k,k+3,k+5)])
        phases.extend([phase]*6)
    mat = material("ra1nyxin Dust", s.dust_color, 0.75)
    bsdf = next(n for n in mat.node_tree.nodes if n.bl_idname == 'ShaderNodeBsdfPrincipled')
    bsdf.inputs["Emission Color"].default_value = (*s.dust_color, 1)
    bsdf.inputs["Emission Strength"].default_value = s.dust_emission
    obj = mesh_object("ra1nyxin Dust", verts, faces, collection(context, "粉尘"), [mat])
    obj.location = s.dust_center
    attr = obj.data.attributes.new("dust_phase", 'FLOAT', 'POINT')
    for item, phase in zip(attr.data, phases):
        item.value = phase
    group = bpy.data.node_groups.new("ra1nyxin Dust Motion", 'GeometryNodeTree')
    group.interface.new_socket(name="Geometry", in_out='INPUT', socket_type='NodeSocketGeometry')
    group.interface.new_socket(name="Geometry", in_out='OUTPUT', socket_type='NodeSocketGeometry')
    nodes, links = group.nodes, group.links
    inp, out = nodes.new("NodeGroupInput"), nodes.new("NodeGroupOutput")
    position = nodes.new("GeometryNodeSetPosition")
    phase_node = nodes.new("GeometryNodeInputNamedAttribute")
    phase_node.data_type = 'FLOAT'
    phase_node.inputs["Name"].default_value = "dust_phase"
    time = nodes.new("GeometryNodeInputSceneTime")
    mul = nodes.new("ShaderNodeMath")
    mul.operation = 'MULTIPLY'
    mul.inputs[1].default_value = s.dust_speed
    add = nodes.new("ShaderNodeMath")
    add.operation = 'ADD'
    links.new(time.outputs["Seconds"], mul.inputs[0])
    links.new(mul.outputs[0], add.inputs[0])
    links.new(phase_node.outputs["Attribute"], add.inputs[1])
    vec = nodes.new("ShaderNodeCombineXYZ")
    for i, (operation, strength) in enumerate((('SINE', 1), ('COSINE', 0.8), ('SINE', 0.45))):
        trig = nodes.new("ShaderNodeMath")
        trig.operation = operation
        amp = nodes.new("ShaderNodeMath")
        amp.operation = 'MULTIPLY'
        amp.inputs[1].default_value = s.dust_drift * strength
        links.new(add.outputs[0], trig.inputs[0])
        links.new(trig.outputs[0], amp.inputs[0])
        links.new(amp.outputs[0], vec.inputs[i])
    links.new(inp.outputs["Geometry"], position.inputs["Geometry"])
    links.new(vec.outputs[0], position.inputs["Offset"])
    links.new(position.outputs["Geometry"], out.inputs["Geometry"])
    obj.modifiers.new("Dust Motion", 'NODES').node_group = group
    return obj


def replace_material(context, s):
    obj = context.active_object
    if not obj or obj.type not in {'MESH', 'CURVE', 'SURFACE', 'FONT'}:
        raise ValueError("请先选择一个支持材质的物体")
    if not obj.is_editable:
        raise ValueError("所选物体不可编辑")
    if s.mat_geometry and obj.type != 'MESH':
        raise ValueError("几何起伏需要网格物体；请关闭此选项或先转换为网格")
    if s.mat_geometry and len(obj.data.polygons) * (4 ** s.mat_geometry_levels) > 1500000:
        raise ValueError("细分后的面数过多，请降低几何细分级别")
    mat = material("ra1nyxin " + MATERIALS[s.material_preset][0], s.mat_color, s.mat_roughness)
    bsdf = next(n for n in mat.node_tree.nodes if n.bl_idname == 'ShaderNodeBsdfPrincipled')
    bsdf.inputs["Metallic"].default_value = s.mat_metallic
    bsdf.inputs["Transmission Weight"].default_value = s.mat_transmission
    bsdf.inputs["IOR"].default_value = s.mat_ior
    bsdf.inputs["Sheen Weight"].default_value = s.mat_sheen
    bsdf.inputs["Subsurface Weight"].default_value = s.mat_subsurface
    bsdf.inputs["Emission Color"].default_value = (*s.mat_color, 1)
    bsdf.inputs["Emission Strength"].default_value = s.mat_emission
    nodes, links = mat.node_tree.nodes, mat.node_tree.links
    if s.mat_pattern != 'NONE':
        texcoord = nodes.new("ShaderNodeTexCoord")
        mapping = nodes.new("ShaderNodeVectorMath")
        mapping.operation = 'MULTIPLY'
        mapping.inputs[1].default_value = (s.mat_scale, s.mat_scale, s.mat_scale)
        links.new(texcoord.outputs["Generated"], mapping.inputs[0])
        if s.mat_pattern == 'TILE':
            texture = nodes.new("ShaderNodeTexBrick")
            texture.inputs["Scale"].default_value = 1
            texture.inputs["Color1"].default_value = (*s.mat_color, 1)
            texture.inputs["Color2"].default_value = (*s.mat_color, 1)
            texture.inputs["Mortar"].default_value = (s.mat_grout, s.mat_grout, s.mat_grout, 1)
            texture.inputs["Mortar Size"].default_value = s.mat_grout_width
            links.new(texture.outputs["Color"], bsdf.inputs["Base Color"])
            bump_source = texture.outputs["Fac"]
        elif s.mat_pattern == 'WOOD':
            # Directional fibres and irregular annual rings in object coordinates.
            mapping.inputs[1].default_value = (s.mat_scale, s.mat_scale, s.mat_scale * 0.08)
            texture = nodes.new("ShaderNodeTexNoise")
            texture.inputs["Scale"].default_value = 1
            texture.inputs["Detail"].default_value = 5
            texture.inputs["Roughness"].default_value = 0.7
            rings = nodes.new("ShaderNodeTexWave")
            rings.wave_type = 'RINGS'
            rings.rings_direction = 'Z'
            rings.inputs["Scale"].default_value = 0.8
            rings.inputs["Distortion"].default_value = 2.5
            rings.inputs["Detail"].default_value = 3
            links.new(mapping.outputs["Vector"], rings.inputs["Vector"])
            grain = nodes.new("ShaderNodeMixRGB")
            grain.blend_type = 'MULTIPLY'
            grain.inputs[0].default_value = 0.35
            links.new(texture.outputs["Fac"], grain.inputs[1])
            links.new(rings.outputs["Fac"], grain.inputs[2])
            bump_source = grain.outputs["Color"]
        else:
            texture = nodes.new("ShaderNodeTexNoise")
            texture.inputs["Scale"].default_value = 1
            if s.mat_pattern == 'BRUSH':
                mapping.inputs[1].default_value = (s.mat_scale * 20, s.mat_scale, s.mat_scale)
            bump_source = texture.outputs["Fac"]
        links.new(mapping.outputs["Vector"], texture.inputs["Vector"])
        bump = nodes.new("ShaderNodeBump")
        bump.inputs["Strength"].default_value = s.mat_bump
        bump.inputs["Distance"].default_value = 0.05
        links.new(bump_source, bump.inputs["Height"])
        links.new(bump.outputs["Normal"], bsdf.inputs["Normal"])
        if s.mat_pattern in {'WOOD', 'NOISE'}:
            ramp = nodes.new("ShaderNodeValToRGB")
            ramp.color_ramp.elements[0].color = tuple(c * 0.45 for c in s.mat_color) + (1,)
            ramp.color_ramp.elements[1].color = (*s.mat_color, 1)
            links.new(bump_source, ramp.inputs["Fac"])
            links.new(ramp.outputs["Color"], bsdf.inputs["Base Color"])
    # Modifiers operate on this object only, leaving the source mesh editable.
    owned = obj.get("_ra1nyxin_material_modifiers", {})
    for key, expected in (("displace", 'DISPLACE'), ("subdivision", 'SUBSURF')):
        name = owned.get(key) if hasattr(owned, "get") else None
        existing = obj.modifiers.get(name) if name else None
        if existing and existing.type == expected:
            obj.modifiers.remove(existing)
    if s.mat_geometry:
        sub = obj.modifiers.new("ra1nyxin Material Subdivision", 'SUBSURF')
        sub.subdivision_type = 'SIMPLE'
        sub.levels = sub.render_levels = s.mat_geometry_levels
        displacement = obj.modifiers.new("ra1nyxin Material Relief", 'DISPLACE')
        tex = bpy.data.textures.new("ra1nyxin Material Relief", type='WOOD' if s.mat_pattern == 'WOOD' else 'CLOUDS')
        tex.noise_scale = max(0.01, min(2, 1 / s.mat_scale))
        if s.mat_pattern == 'WOOD':
            tex.wood_type = 'BANDNOISE'
        displacement.texture = tex
        displacement.texture_coords = 'LOCAL'
        displacement.strength = s.mat_geometry_strength
        displacement.mid_level = 0.5
        obj["_ra1nyxin_material_modifiers"] = {"subdivision": sub.name, "displace": displacement.name}
    elif "_ra1nyxin_material_modifiers" in obj:
        del obj["_ra1nyxin_material_modifiers"]
    # Preserve shared mesh/material slots on other objects.
    if obj.data.users > 1 or obj.data.library:
        obj.data = obj.data.copy()
    if len(obj.material_slots):
        obj.active_material = mat
    else:
        obj.data.materials.append(mat)
    light = obj.get("_ra1nyxin_emission_light")
    if not isinstance(light, bpy.types.Object) or light.type != 'LIGHT' or light.parent != obj:
        light = None
    if s.mat_emission > 0 and s.mat_light_enabled:
        if light is None:
            data = bpy.data.lights.new("材质辅助光", 'POINT')
            light = bpy.data.objects.new("材质辅助光", data)
            target_collection = next(iter(obj.users_collection), context.scene.collection)
            target_collection.objects.link(light)
            light.parent = obj
            obj["_ra1nyxin_emission_light"] = light
        light.location = tuple(sum(corner[i] for corner in obj.bound_box) / 8 for i in range(3))
        light.data.energy = s.mat_light_power
        light.data.color = s.mat_color
        light.data.shadow_soft_size = s.mat_light_radius
        # A point light inside a closed emissive mesh would otherwise be occluded.
        light.data.use_shadow = False
    elif light is not None:
        bpy.data.objects.remove(light, do_unlink=True)
        if "_ra1nyxin_emission_light" in obj:
            del obj["_ra1nyxin_emission_light"]
    elif "_ra1nyxin_emission_light" in obj:
        del obj["_ra1nyxin_emission_light"]
    return mat

