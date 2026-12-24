bl_info = {
    "name": "ra1nyxinMenu",
    "author": "ra1nyxin",
    "version": (0, 8, 0),
    "blender": (4, 2, 0),
    "location": "View3D > Sidebar > ra1nyxin",
    "description": "Scene generators, animated dust and material presets",
    "category": "3D View",
}

import math

import bpy
from bpy.props import BoolProperty, EnumProperty, FloatProperty, FloatVectorProperty, IntProperty, PointerProperty, StringProperty
from .generators import generate_sky, generate_ground, generate_cloud, generate_fog, generate_rain, generate_light, scatter, RM_OT_import_mc, RM_OT_import_java
from .effects import PRESETS, MATERIALS, apply_preset, make_dust, replace_material

PRESET_ITEMS = {section: [(key, value[0], "") for key, value in presets.items()] for section, presets in PRESETS.items()}
MATERIAL_ITEMS = [(key, value[0], "") for key, value in MATERIALS.items()]


def update_material_preset(settings, context):
    apply_preset(settings)


class RM_Settings(bpy.types.PropertyGroup):
    section: EnumProperty(name="生成器", items=[('SKY', "天空", ""), ('GROUND', "地面", ""), ('CLOUD', "云", ""), ('FOG', "体积雾", ""), ('RAIN', "下雨", ""), ('LIGHT', "光影", ""), ('TREE', "树林", ""), ('GRASS', "草地", ""), ('DUST', "粉尘", ""), ('MATERIAL', "材质", ""), ('MC', "MC人物", "")])
    cloud_preset: EnumProperty(name="预设", items=PRESET_ITEMS['CLOUD'])
    mc_username: StringProperty(name="Java 正版游戏名", maxlen=16)
    mc_arm: EnumProperty(name="手臂类型", items=[('WIDE', "粗手臂 Steve", ""), ('SLIM', "细手臂 Alex", "")], default='WIDE')
    mc_pack: BoolProperty(name="打包皮肤到 blend", default=True)
    mc_pixel_size: FloatProperty(name="每像素尺寸", default=0.0625, min=0.001, max=10, subtype='DISTANCE', precision=4)
    fog_preset: EnumProperty(name="预设", items=PRESET_ITEMS['FOG'])
    rain_preset: EnumProperty(name="预设", items=PRESET_ITEMS['RAIN'])
    grass_preset: EnumProperty(name="预设", items=PRESET_ITEMS['GRASS'])
    dust_preset: EnumProperty(name="预设", items=PRESET_ITEMS['DUST'])
    material_preset: EnumProperty(name="材质预设", items=MATERIAL_ITEMS, update=update_material_preset)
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
    cloud_size: FloatVectorProperty(name="范围", subtype='XYZ', size=3, default=(16, 12, 6), min=0.1, max=1000)
    cloud_center: FloatVectorProperty(name="中心位置", subtype='XYZ', size=3, default=(0, 0, 12))
    cloud_density: FloatProperty(name="密度", default=0.8, min=0, max=20)
    cloud_scale: FloatProperty(name="云团尺度", default=3.5, min=0.1, max=100)
    cloud_detail: FloatProperty(name="细节", default=5, min=0, max=15)
    cloud_threshold: FloatProperty(name="云量阈值", default=0.15, min=0, max=0.95)
    cloud_edge: FloatProperty(name="边缘柔和度", default=0.18, min=0.01, max=1)
    cloud_distortion: FloatProperty(name="噪声扭曲", default=0.25, min=0, max=20)
    cloud_seed: IntProperty(name="随机种子", default=1, min=0)
    cloud_anisotropy: FloatProperty(name="各向异性", default=0.2, min=-0.99, max=0.99)
    cloud_color: FloatVectorProperty(name="颜色", subtype='COLOR', size=3, min=0, max=1, default=(0.95, 0.97, 1))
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
    dust_count: IntProperty(name="颗粒数量", default=1200, min=1, max=20000)
    dust_size: FloatVectorProperty(name="范围", subtype='XYZ', size=3, default=(10, 10, 6), min=0.1, max=1000)
    dust_center: FloatVectorProperty(name="中心位置", subtype='XYZ', size=3, default=(0, 0, 3))
    dust_radius: FloatProperty(name="颗粒半径", default=0.009, min=0.0001, max=1, precision=4)
    dust_variation: FloatProperty(name="大小变化", default=0.7, min=0, max=0.95)
    dust_seed: IntProperty(name="随机种子", default=1, min=0)
    dust_speed: FloatProperty(name="漂浮速度", default=0.6, min=0, max=20)
    dust_drift: FloatProperty(name="漂浮幅度", default=0.16, min=0, max=10)
    dust_color: FloatVectorProperty(name="颗粒颜色", subtype='COLOR', size=3, min=0, max=1, default=(0.8, 0.7, 0.52))
    dust_emission: FloatProperty(name="自发光强度", default=0, min=0, max=100)
    mat_color: FloatVectorProperty(name="基础颜色", subtype='COLOR', size=3, min=0, max=1, default=(0.55, 0.58, 0.62))
    mat_metallic: FloatProperty(name="金属度", default=1, min=0, max=1)
    mat_roughness: FloatProperty(name="粗糙度", default=0.22, min=0, max=1)
    mat_transmission: FloatProperty(name="透射", default=0, min=0, max=1)
    mat_sheen: FloatProperty(name="绒面强度", default=0, min=0, max=1)
    mat_subsurface: FloatProperty(name="次表面散射", default=0, min=0, max=1)
    mat_light_enabled: BoolProperty(name="添加辅助光", default=True, description="创建跟随物体的点光源，让 Eevee 照亮周围环境")
    mat_light_power: FloatProperty(name="辅助光功率", default=200, min=0, max=1000000, subtype='POWER')
    mat_light_radius: FloatProperty(name="辅助光半径", default=0.25, min=0, max=100, subtype='DISTANCE')
    mat_emission: FloatProperty(name="自发光强度", default=0, min=0, max=100)
    mat_geometry: BoolProperty(name="生成几何起伏", default=False, description="为整个网格添加细分和置换修改器")
    mat_geometry_strength: FloatProperty(name="起伏高度", default=0.025, min=0, max=1, subtype='DISTANCE', precision=3)
    mat_geometry_levels: IntProperty(name="几何细分级别", default=2, min=0, max=4)
    mat_ior: FloatProperty(name="折射率", default=1.45, min=1, max=4)
    mat_pattern: EnumProperty(name="纹理", items=[('NONE', "无", ""), ('TILE', "瓷砖", ""), ('NOISE', "颗粒", ""), ('WOOD', "木纹", ""), ('BRUSH', "拉丝", "")], default='NONE')
    mat_scale: FloatProperty(name="纹理尺度", default=5, min=0.01, max=500)
    mat_bump: FloatProperty(name="纹理凹凸", default=0.15, min=0, max=1)
    mat_grout: FloatProperty(name="砖缝亮度", default=0.15, min=0, max=1)
    mat_grout_width: FloatProperty(name="砖缝宽度", default=0.02, min=0, max=0.2)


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
            elif s.section == 'CLOUD':
                generate_cloud(context, s)
            elif s.section == 'FOG':
                generate_fog(context, s)
            elif s.section == 'RAIN':
                generate_rain(context, s)
            elif s.section == 'LIGHT':
                generate_light(context, s)
            elif s.section == 'DUST':
                make_dust(context, s)
            elif s.section == 'MATERIAL':
                replace_material(context, s)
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


class RM_OT_apply_preset(bpy.types.Operator):
    bl_idname = "ra1nyxin_menu.apply_preset"
    bl_label = "应用预设参数"
    bl_description = "将所选预设写入面板参数，之后仍可调整"
    bl_options = {'REGISTER', 'UNDO'}

    def execute(self, context):
        settings = context.scene.ra1nyxin_menu
        if settings.section not in {'CLOUD', 'FOG', 'RAIN', 'GRASS', 'DUST', 'MATERIAL'}:
            return {'CANCELLED'}
        apply_preset(settings)
        return {'FINISHED'}


FIELDS = {
    'SKY': ("sky_elevation", "sky_rotation", "sky_strength", "sky_size", "sky_intensity", "sky_air", "sky_dust", "sky_ozone", "sky_sun_disc", "sky_altitude", "sky_clouds", "sky_cloud_scale", "sky_cloud_coverage", "sky_cloud_opacity", "sky_cloud_color"),
    'GROUND': ("ground_type", "ground_center", "ground_size", "ground_rectangular", "ground_y_size", "ground_resolution", "ground_ridge", "ground_crater_depth", "ground_height", "ground_scale", "ground_detail", "ground_roughness", "ground_seed", "ground_base", "ground_falloff", "ground_smooth", "ground_color"),
    'CLOUD': ("cloud_size", "cloud_center", "cloud_density", "cloud_scale", "cloud_detail", "cloud_threshold", "cloud_edge", "cloud_distortion", "cloud_seed", "cloud_anisotropy", "cloud_color"),
    'FOG': ("fog_size", "fog_center", "fog_height", "fog_falloff", "fog_density", "fog_color", "fog_anisotropy", "fog_noise", "fog_noise_scale", "fog_noise_detail", "fog_noise_roughness", "fog_noise_distortion"),
    'RAIN': ("rain_count", "rain_size", "rain_center", "rain_height", "rain_length", "rain_width", "rain_speed", "rain_speed_variation", "rain_roughness", "rain_wind", "rain_direction", "rain_variation", "rain_seed", "rain_color"),
    'LIGHT': ("light_target", "light_type", "light_spot_size", "light_spot_blend", "light_power", "light_fill", "light_rim", "light_distance", "light_height", "light_size", "light_angle", "light_color", "light_use_fill", "light_fill_color", "light_use_rim", "light_rim_color"),
    'TREE': ("tree_type", "tree_fronds", "tree_droop", "tree_count", "tree_spacing", "tree_seed", "tree_height", "tree_trunk_radius", "tree_crown_radius", "tree_layers", "tree_scale_min", "tree_scale_max", "tree_slope", "tree_align", "tree_min_height", "tree_max_height", "tree_bark", "tree_leaf"),
    'DUST': ("dust_count", "dust_size", "dust_center", "dust_radius", "dust_variation", "dust_seed", "dust_speed", "dust_drift", "dust_color", "dust_emission"),
    'MATERIAL': ("mat_color", "mat_metallic", "mat_roughness", "mat_transmission", "mat_ior", "mat_sheen", "mat_subsurface", "mat_emission", "mat_light_enabled", "mat_light_power", "mat_light_radius", "mat_pattern", "mat_scale", "mat_bump", "mat_grout", "mat_grout_width", "mat_geometry", "mat_geometry_strength", "mat_geometry_levels"),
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
        if s.section == 'MC':
            layout.prop(s, "mc_arm")
            layout.prop(s, "mc_pack")
            layout.prop(s, "mc_pixel_size")
            layout.label(text="从 3D 游标位置生成")
            layout.operator("ra1nyxin_menu.import_mc", icon='FILE_IMAGE')
            layout.separator()
            layout.prop(s, "mc_username")
            layout.operator("ra1nyxin_menu.import_java", icon='URL')
            layout.label(text="在线皮肤和披风会自动打包")
            return
        if s.section in {'TREE', 'GRASS'}:
            layout.label(text="先选中散布用的网格表面", icon='INFO')
        if s.section == 'MATERIAL':
            layout.label(text="先选中需要替换材质的物体", icon='INFO')
            layout.label(text="替换当前活动材质槽")
            if s.mat_geometry:
                layout.label(text="几何起伏作用于整个网格", icon='INFO')
        if s.section in {'CLOUD', 'FOG', 'RAIN', 'GRASS', 'DUST', 'MATERIAL'}:
            preset = layout.box()
            preset.prop(s, "material_preset" if s.section == 'MATERIAL' else s.section.lower() + "_preset")
            preset.operator("ra1nyxin_menu.apply_preset", icon='PRESET')
        box = layout.box()
        for field in FIELDS[s.section]:
            if field in {"mat_light_enabled", "mat_light_power", "mat_light_radius"} and (s.mat_emission <= 0 or (field != "mat_light_enabled" and not s.mat_light_enabled)):
                continue
            if field in {"mat_geometry_strength", "mat_geometry_levels"} and not s.mat_geometry:
                continue
            if field in {"mat_scale", "mat_bump"} and s.mat_pattern == 'NONE':
                continue
            if field in {"mat_grout", "mat_grout_width"} and s.mat_pattern != 'TILE':
                continue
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
        labels = {'SKY': '生成天空', 'GROUND': '生成地面', 'CLOUD': '生成云', 'FOG': '生成体积雾', 'RAIN': '生成下雨',
                  'LIGHT': '生成光影', 'TREE': '生成树林', 'GRASS': '生成草地', 'DUST': '生成粉尘', 'MATERIAL': '替换活动材质'}
        layout.operator("ra1nyxin_menu.generate", text=labels[s.section], icon='MATERIAL' if s.section == 'MATERIAL' else 'ADD')


classes = (RM_Settings, RM_OT_generate, RM_OT_apply_preset, RM_OT_import_mc, RM_OT_import_java, RM_PT_panel)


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

