import base64, json, os, sys, tempfile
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
 assert abs(items[2].data.vertices[1].co.x-items[2].data.vertices[0].co.x-0.1875)<1e-6
 print('JAVA_API_AND_CAPE_PASSED')
addon.unregister()
