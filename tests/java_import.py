import base64, json, os, sys, tempfile, urllib.error
from pathlib import Path
from unittest.mock import patch
import bpy
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import ra1nyxinMenu as addon
from ra1nyxinMenu import generators as gen
addon.register()
class Response:
 def __init__(self, data): self.data=data; self.status=200
 def __enter__(self): return self
 def __exit__(self,*args): pass
 def read(self,n): return self.data
skin_url='http://textures.minecraft.net/texture/abcdef1234'
cape_url='http://textures.minecraft.net/texture/abcdef5678'
encoded=base64.b64encode(json.dumps({'textures':{'SKIN':{'url':skin_url},'CAPE':{'url':cape_url}}}).encode()).decode()
def api(req,timeout):
 if 'api.mojang.com' in req.full_url:
  return Response(json.dumps({'id':'a'*32,'name':'TestUser'}).encode())
 return Response(json.dumps({'name':'TestUser','properties':[{'name':'textures','value':encoded}]}).encode())
class Opener:
 def open(self,req,timeout):
  assert req.full_url.startswith('https://textures.minecraft.net/texture/')
  return Response(b'\x89PNG\r\n\x1a\nmock')
with patch.object(gen.urllib.request,'urlopen',api), patch.object(gen.urllib.request,'build_opener',lambda *args:Opener()):
 result=gen.fetch_java_profile('TestUser')
 assert result['cape'] and result['skin']
# Retry transient connection and response-read failures; cap attempts at three.
attempts = {'api': 0, 'download': 0}
def flaky_api(req, timeout):
 attempts['api'] += 1
 if attempts['api'] < 3:
  raise urllib.error.URLError('temporary')
 return api(req, timeout)
class FlakyResponse(Response):
 def read(self, n):
  attempts['download'] += 1
  if attempts['download'] < 3:
   raise TimeoutError('read timeout')
  return super().read(n)
class FlakyOpener:
 def open(self, req, timeout): return FlakyResponse(b'\x89PNG\r\n\x1a\nmock')
with patch.object(gen.urllib.request,'urlopen',flaky_api), patch.object(gen.urllib.request,'build_opener',lambda *args:FlakyOpener()), patch.object(gen.time,'sleep'):
 assert gen.fetch_java_profile('TestUser')['skin']
 assert attempts['api'] == 4 and attempts['download'] == 4
attempts['api'] = 0
def failed_api(req,timeout):
 attempts['api'] += 1
 raise urllib.error.URLError('offline')
with patch.object(gen.urllib.request,'urlopen',failed_api), patch.object(gen.time,'sleep'):
 try:
  gen.fetch_java_profile('TestUser')
  raise AssertionError('network failure accepted')
 except RuntimeError: pass
 assert attempts['api'] == 3
try:
 gen.fetch_java_profile('invalid/name')
 raise AssertionError('invalid username accepted')
except ValueError: pass
with tempfile.TemporaryDirectory() as folder:
 def image(path,w,h):
  im=bpy.data.images.new('fixture',width=w,height=h,alpha=True)
  im.filepath_raw=path;im.file_format='PNG';im.save();bpy.data.images.remove(im)
 skin=os.path.join(folder,'skin.png');cape=os.path.join(folder,'cape.png')
 image(skin,64,64);image(cape,64,32)
 items=gen.import_character(bpy.context,skin,'SLIM',True,0.0625,cape)
 body=items[0];cloak=items[-1]
 assert cloak.name.startswith('MC 披风') and cloak.parent==body
 assert len(cloak.data.polygons)==6
 assert cloak.data.materials[0].node_tree.nodes.get('Image Texture').image.packed_file
 assert cloak.location.z==0.75
 # The exterior (+Y) uses the front design on the cape texture.
 poly=cloak.data.polygons[2]
 uv=cloak.data.uv_layers.active.data
 xs=[uv[i].uv.x for i in poly.loop_indices]
 assert abs(min(xs)-1/64)<1e-6 and abs(max(xs)-11/64)<1e-6
 from mathutils import Matrix
 bpy.context.view_layer.update()
 relative = body.matrix_world.inverted() @ cloak.matrix_world
 for change in (Matrix.Translation((3,2,1)), Matrix.Rotation(0.7,4,'Z'), Matrix.Diagonal((2,2,2,1))):
  body.matrix_world = change @ body.matrix_world
  bpy.context.view_layer.update()
  actual=body.matrix_world.inverted() @ cloak.matrix_world
  assert max(abs(actual[r][c]-relative[r][c]) for r in range(4) for c in range(4)) < 1e-5
 assert abs(items[2].data.vertices[1].co.x-items[2].data.vertices[0].co.x-0.1875)<1e-6
 print('JAVA_API_AND_CAPE_PASSED')
addon.unregister()
