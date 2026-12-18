import bpy,sys,os,tempfile
from pathlib import Path
from mathutils import Vector
sys.path.insert(0,str(Path.cwd()))
import ra1nyxinMenu as addon
from ra1nyxinMenu.effects import PRESETS
bpy.context.preferences.view.language='zh_HANS'
addon.register()
scene=bpy.context.scene
s=scene.ra1nyxin_menu
s.section='CLOUD'
for name in PRESETS['CLOUD']:
 s.cloud_preset=name
 assert bpy.ops.ra1nyxin_menu.apply_preset()=={'FINISHED'}
 assert bpy.ops.ra1nyxin_menu.generate()=={'FINISHED'}
 print('CLOUD_PRESET',name)
assert len([c for c in bpy.data.collections if c.name=='云' or c.name.startswith('云.')])==4
for o in list(scene.objects): bpy.data.objects.remove(o,do_unlink=True)
s.cloud_preset='CUMULUS'
bpy.ops.ra1nyxin_menu.apply_preset()
s.cloud_center=(0,0,0)
bpy.ops.ra1nyxin_menu.generate()
cloud=next(o for o in scene.objects if o.name.startswith('Cloud'))
mat=cloud.data.materials[0]
assert any(n.bl_idname=='ShaderNodeVolumePrincipled' and n.outputs['Volume'].is_linked for n in mat.node_tree.nodes)
camdata=bpy.data.cameras.new('cam'); cam=bpy.data.objects.new('cam',camdata);scene.collection.objects.link(cam)
cam.location=(0,-30,6);cam.rotation_euler=(Vector((0,0,0))-cam.location).to_track_quat('-Z','Y').to_euler()
camdata.type='ORTHO';camdata.ortho_scale=22;scene.camera=cam
world=bpy.data.worlds.new('test world');world.use_nodes=True;scene.world=world
bg=next(n for n in world.node_tree.nodes if n.bl_idname=='ShaderNodeBackground')
bg.inputs['Color'].default_value=(0.25,0.45,0.75,1);bg.inputs['Strength'].default_value=0.7
lightdata=bpy.data.lights.new('sun','SUN');lightdata.energy=3
light=bpy.data.objects.new('sun',lightdata);scene.collection.objects.link(light);light.rotation_euler=(0.4,-0.4,0)
scene.render.engine='CYCLES';scene.cycles.samples=32
scene.render.resolution_x=96;scene.render.resolution_y=96;scene.render.resolution_percentage=100
scene.render.image_settings.file_format='OPEN_EXR';scene.view_settings.view_transform='Standard'
def render(visible):
 cloud.hide_render=not visible
 path=os.path.join(tempfile.gettempdir(),'rm_volume_'+str(visible)+'.exr')
 scene.render.filepath=path;bpy.ops.render.render(write_still=True)
 img=bpy.data.images.load(path,check_existing=False);data=list(img.pixels);bpy.data.images.remove(img);os.unlink(path)
 return data
without=render(False);with_cloud=render(True)
difference=sum(abs(a-b) for i,(a,b) in enumerate(zip(without,with_cloud)) if i%4!=3)/len(without)
print('CLOUD_RENDER_DIFFERENCE',difference)
assert difference>0.001
print('CLOUD_TEST_PASSED')
