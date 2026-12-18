import bpy,sys,os,tempfile
from pathlib import Path
sys.path.insert(0,str(Path.cwd()))
import ra1nyxinMenu as addon
addon.register()
sc=bpy.context.scene
for obj in list(sc.objects): bpy.data.objects.remove(obj,do_unlink=True)
sc.world.use_nodes=True
next(n for n in sc.world.node_tree.nodes if n.bl_idname=='ShaderNodeBackground').inputs['Strength'].default_value=0
bpy.ops.mesh.primitive_plane_add(size=8)
plane=bpy.context.object
mat=bpy.data.materials.new('floor');mat.use_nodes=True
plane.data.materials.append(mat)
bpy.ops.mesh.primitive_cube_add(size=1,location=(0,0,1))
cube=bpy.context.object
s=sc.ra1nyxin_menu
s.section='MATERIAL';s.material_preset='NEON';s.mat_color=(0.2,1,0.1);s.mat_light_power=250
assert bpy.ops.ra1nyxin_menu.generate()=={'FINISHED'}
light=cube.get('_ra1nyxin_emission_light')
assert light and light.parent==cube and not light.data.use_shadow
assert bpy.ops.ra1nyxin_menu.generate()=={'FINISHED'}
assert cube.get('_ra1nyxin_emission_light')==light
assert len([o for o in bpy.data.objects if o.type=='LIGHT'])==1
cam_data=bpy.data.cameras.new('Camera'); cam=bpy.data.objects.new('Camera',cam_data);sc.collection.objects.link(cam)
cam.location=(0,0,8);sc.camera=cam;cam_data.type='ORTHO';cam_data.ortho_scale=8
sc.render.engine='BLENDER_EEVEE';sc.render.resolution_x=64;sc.render.resolution_y=64;sc.render.resolution_percentage=100
sc.render.image_settings.file_format='OPEN_EXR';sc.view_settings.view_transform='Standard'
def render(enabled):
 light.hide_render=not enabled
 path=os.path.join(tempfile.gettempdir(), 'rm_floor_'+str(enabled)+'.exr')
 sc.render.filepath=path;bpy.ops.render.render(write_still=True)
 img=bpy.data.images.load(path,check_existing=False);p=list(img.pixels);bpy.data.images.remove(img);os.unlink(path)
 # Plane pixels outside cube silhouette.
 return sum(p[(y*64+x)*4+1] for y in range(10,22) for x in range(10,54))/(12*44)
dark=render(False); lit=render(True)
print('FLOOR_BRIGHTNESS',dark,lit,flush=True)
assert lit > dark + 0.01
s.material_preset='STEEL'
assert bpy.ops.ra1nyxin_menu.generate()=={'FINISHED'}
assert cube.get('_ra1nyxin_emission_light') is None
assert not any(o.type=='LIGHT' for o in bpy.data.objects)
print('EEVEE_LIGHT_TEST_PASSED')

