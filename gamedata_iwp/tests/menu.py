"""Verify menu resources and run the LuaJIT character creation fixture."""
from pathlib import Path as P
import re,collections,functools
def tx(f):return f.read_bytes().decode('latin1').replace('\r','')
def clean(s):return s.split(';')[0].split('//')[0].strip(' \t\r\n')
def index(root):return {i.relative_to(root).as_posix().lower():i for i in P(root).rglob('*') if i.is_file()}
class Ini:
 def __init__(self,root,entry='system.ltx'):
  self.files=index(root);self.sections={};self.parents={};self.paths={};self.missing=[];self.dupes=[];self.includes=[];self.load(entry)
  self.fail=[(k,p) for k,v in self.parents.items() for p in v if p and p not in self.sections]
  self.all={k:self.resolve(k) for k in self.sections}
 def load(self,key,level=0):
  if level>20:raise ValueError(key)
  f=self.files[key]; name=None;self.includes.append(key)
  for no,row in enumerate(tx(f).split('\n'),1):
   line=clean(row).removeprefix('ï»¿')
   if not line: continue
   m=re.match(r'^#include\s*"([^"]+)"',line)
   if m:
    import posixpath
    sub=posixpath.normpath(posixpath.join(posixpath.dirname(key),m[1].lower().replace('\\','/')))
    if sub in self.files:self.load(sub,level+1)
    else:self.missing.append((key,sub))
    continue
   m=re.match(r'^\[([^\]]+)\]\s*(?::\s*(.*))?',line)
   if m:
    name=m[1].lower().strip()
    if name in self.sections:self.dupes.append((name,self.paths[name],(key,no)))
    self.paths[name]=(key,no)
    self.parents[name]=[p.strip().lower() for p in (m[2] or '').split(',') if p.strip()]
    self.sections[name]={}
   elif name:
    x,_,y=line.partition('=');self.sections[name][x.strip()]=y.strip().strip('"')
 @functools.lru_cache(None)
 def resolve(self,k):
  d={}
  for p in self.parents.get(k,[]):d.update(self.resolve(p))
  d.update(self.sections.get(k,{}));return d

import xml.etree.ElementTree as E
import json,sys,subprocess,tempfile
def xml(p):return E.fromstring(re.sub('<!--.*?-->','',tx(p),flags=re.S))
def gettex(c):
 t={}
 for f in (c/'ui/textures_descr').glob('*.xml'):
  for m in re.finditer(r'<texture\s+id\s*=\s*"([^"]+)"',re.sub('<!--.*?-->','',tx(f),flags=re.S)):t[m[1]]=f.name
 return t
def tags(node,pre=''):
 return set(x for ch in node for x in [pre+ch.tag,*tags(ch,pre+ch.tag+':')])
if len(sys.argv)!=3:
 raise SystemExit("Usage: menu.py <clean P01 gamedata> <P01f gamedata overlay>")
c=P(sys.argv[1])/'configs'
gd=P(sys.argv[2])
u=gd/'configs/ui'
src=tx(gd/'scripts/ui_mm_faction_select.script')
req=set(re.findall(r'xml:Init\w+\s*\(\s*"([^"]+)"',src))-{'main_dialog:popup_faction:btn_'}
data={}
for key,n in [('items','new_game_loadouts'),('maps','new_game_start_locations'),('options','new_game_options'),('icons','player_icons')]:
 data[key]=Ini(c,'plugins/'+n+'.ltx').all
fac=[k[:-8] for k in data['items'] if k.endswith('_loadout')]
req.update('main_dialog:popup_faction:btn_'+k for k in fac if k!='zombied')
tex=gettex(c)
for f in u.glob('ui_mm_faction_select*.xml'):
 tree=xml(f)
 missing=req-tags(tree)
 print(f.name,'missing controls',missing)
 refs={e.text.strip() for e in tree.iter('texture') if e.text and e.text.strip()}
 refs.update('ui_new_game_flair_'+k for k in fac)
 refs.update('ui_new_game_map_'+v.split(',')[0] for k in fac for v in data['maps'][k+'_start_locations'].values())
 refs.update(x for k in fac for x in data['icons'][k+'_portraits'])
 unknown=[x for x in sorted(refs) if x not in tex and x+'_e' not in tex and '\\' not in x and not all(x+'_'+part in tex for part in ('lt','rt','lb','rb','t','b','l','r','back'))]
 assert not unknown,unknown
 assert not missing
allitems=Ini(c).all
names={k for f in fac for k in data['items'][f+'_loadout']}
for name in list(names):
 assert name in allitems
 if 'ammo_class' in allitems[name]:
  ammo=allitems[name]['ammo_class'].split(',')[0].strip()
  if ammo:names.add(ammo)
data['sys']={k:{x:v for x,v in allitems[k].items() if x in ['ammo_class','box_size','inv_grid_width','inv_grid_height','inv_name','inv_grid_x','inv_grid_y','class','description']} for k in names}
print('profiles',len(fac),'items with ammo',len(names))
def emit(o):
 if isinstance(o,dict):return '{'+','.join('['+emit(k)+']='+emit(v) for k,v in sorted(o.items()))+'}'
 return json.dumps(o,ensure_ascii=False)
with tempfile.TemporaryDirectory() as tmp:
 fixture=P(tmp)/'menu_data.lua'
 fixture.write_bytes(('return '+emit(data)).encode('latin1'))
 subprocess.run(['luajit',P(__file__).with_name('menu.lua'),gd,fixture],check=True)
