from pathlib import Path
import re,subprocess
import sys, tempfile
root=Path(__file__).resolve().parents[2] / 'src'
src=(root/'xrGame/player_hud.cpp').read_text(encoding='latin1')
hdr=(root/'xrGame/player_hud.h').read_text(encoding='latin1')
vector=(root/'xrCore/_vector3d.h').read_text(encoding='latin1')
cfg=Path(sys.argv[1])/'configs'
def fn(src,method):
 start=src.index(method)
 stop=src.index('{',start)
 level=0
 for i in range(stop,len(src)):
  if src[i]=='{':level+=1
  if src[i]=='}':
   level-=1
   if not level:return src[start:i+1]
 assert False
def props(path):
 file=cfg/path
 if not file.is_file() and len(sys.argv)>2:
  file=Path(sys.argv[2])/'configs'/path
 s=file.read_text(encoding='latin1').split('[hud_base]',1)[1].split('\n[',1)[0].split('\n![',1)[0]
 return {k:v.strip() for k,v in re.findall(r'(?m)^(\w+)[ \t]*=[ \t]*([^;\n]+)',s)}
fields={**props('defines.ltx'),**props('mod_system_ixray.ltx')}
def val(key):
 return '{'+','.join(str(float(n))+'f' for n in fields[key].split(','))+'}'
s='''
#include <cmath>
#include <algorithm>
#include <cassert>
#include <cstdio>
#include <vector>
using u32=unsigned;
constexpr float EPS_L=.001f, EPS=.00001f,PI=3.14159265f,PI_DIV_4=PI*.25f;
float _sqrt(float x){return std::sqrt(x);}
void clamp(float& x,float a,float b){x=std::clamp(x,a,b);}
struct Fvector{
 using T=float; using Self=Fvector; using SelfRef=Self&;
 float x{},y{},z{};
 void set(const Self&a){*this=a;}
 void add(const Self&a){x+=a.x;y+=a.y;z+=a.z;}
 void mul(const Self&a,T m){x=a.x*m;y=a.y*m;z=a.z*m;}
 void sub(const Self&a,const Self&b){x=a.x-b.x;y=a.y-b.y;z=a.z-b.z;}
 void mul(T m){mul(*this,m);}
 void mad(const Self&a,T m){x+=a.x*m;y+=a.y*m;z+=a.z*m;}
 T magnitude()const{return std::sqrt(x*x+y*y+z*z);}
 T distance_to_sqr(const Self& b)const{Self d;d.sub(*this,b);return d.x*d.x+d.y*d.y+d.z*d.z;}
'''+fn(vector,'SelfRef spring_inertion(')+'''
};
const Fvector zero_vel{};
struct Fmatrix{
 Fvector c{},rot{};
 void setHPB(float x,float y,float z){rot={x,y,z};}
 void set(const Fmatrix&m){*this=m;}
 void identity(){*this={};}
 void rotateX(float v){rot.y=-v;}
 void rotateY(float v){rot.x=v;}
 void rotateZ(float v){rot.z=v;}
 void translate_over(Fvector x){c=x;}
 void transform_tiny(Fvector&a,Fvector b){a=b;}
 void mulA_43(const Fmatrix&m){c.add(m.c);rot.add(m.rot);}
 void mulB_43(const Fmatrix&m){mulA_43(m);}
};
struct weapon_inertion{
 struct base_params{Fvector position,rotation;};
 struct move_rates{float rate,stop,reverse;};
 move_rates strafe,forward;
 base_params move_jump_offset{},move_fall_offset{},move_landing_offset{},move_landing2_offset{};
 float JumpRate{},FallRate{},LandingRate{},HardLandingRate{};
 Fvector AimForward{},AimBack{};
 base_params move_left_offset,move_right_offset,move_forward_offset,move_back_offset,move_llookout_offset,move_rlookout_offset,turn;
 float turn_return,turn_scale,move_crouch_factor=.5f,move_slow_crouch_factor=.3f,move_slow_factor=.5f;
 bool iwp_motion=true;
};
enum {mcLStrafe=1,mcRStrafe=2,mcBack=4,mcFwd=8,mcCrouch=16,mcAccel=32,mcJump=64,mcFall=128,mcLanding=256,mcLanding2=512};
struct CActor{float roll=0,fFPCamYawMagnitude=0;auto& Orientation(){return *this;}};
struct{Fvector vCameraPosition{};float fTimeDelta=0;u32 dwTimeGlobal=0;}Device;
namespace IwpGameplay {float BreathWeight=0;}
bool IsGameTypeSingle(){return true;}
struct{struct{int GetStaticModel(){return 0;}}ObjectSpace;} Dummy;
auto& Level(){return Dummy;}
struct SGameMtl{enum{flActorObstacle=1,flPassable=2};struct{int value{};bool is(int k){return value&k;}}Flags;};
struct{SGameMtl m;SGameMtl* GetMaterialByIdx(int x){m.Flags.value=x;return &m;}}GMLib;
namespace CDB{enum{OPT_FULL_TEST};struct RESULT{Fvector verts;int material=0;};}
struct {std::vector<CDB::RESULT> v;void r_clear(){}void obb_options(int){} template<class T>void obb_query(int,T&){} auto&r_vec(){return v;}}CollisionQuery;
struct Item{bool shoot=true; float aim=0; bool WpnCanShoot(){return shoot;}float GetAimFactor(){return aim;}void UpdateHudAdditonal(Fmatrix&){}};
struct attachable_hud_item{
 Item item; Item* m_parent_hud_item=&item;
 attachable_hud_item *m_parent=this,*attached_item(int){return this;}
 enum EHudOffsetType{eCollision};
 struct{weapon_inertion m_weapon_inertion;struct{Fvector obb_scale,obb_pos;float dist_max,dist_min,stifness,damping;}m_collision_params;struct{Fvector hands_offsets[2][1];}m_hands_positions;}m_measures;
 struct{Fvector m_halfsize,m_translate;Fmatrix m_rotate;template<class F>void FindContactsClipping(Fvector p,F f,void*d){f(p,d);}}m_collision_box;
 struct{float lean{},strafe{},forward{},turn{},stance=1,Depth{},Lateral{},LandingTime{};bool Airborne=false;Fvector AirPosition{},AirRotation{};}iwp;
 Fvector m_collision_inertia_pos,m_collision_inertia_pos_vel,m_collision_inertia_rot,m_collision_inertia_rot_vel;
'''+fn(hdr,'void ResetCollision()')+'\n'+'\n'.join(fn(src,'void attachable_hud_item::'+m+'(').replace('attachable_hud_item::','') for m in ('AddOffsets','ApplyIwpMotion','UpdateIwpMotion','update_hud_additional'))+'''
 void load(){
 auto&p=m_measures.m_weapon_inertion;
 auto&c=m_measures.m_collision_params;
 auto&h=m_measures.m_hands_positions.hands_offsets;
'''
for event in ('llookout','rlookout','left','right','forward','back','jump','fall','landing','landing2'):
 for typ,member in [('pos','position'),('rot','rotation')]:
  s+=f'p.move_{event}_offset.{member}={val("hud_move_"+event+"_offset_"+typ)};\n'
for event,rate in [('jump','JumpRate'),('fall','FallRate'),('landing','LandingRate'),('landing2','HardLandingRate')]:
 s+=f'p.{rate}={val("hud_move_"+event+"_time")};\n'
for name in ('Forward','Back'):
 s+=f'p.Aim{name}={val("move_"+name.lower()+"_aim_hud_offset_pos")};\n'
for i,(typ,member) in enumerate([('pos','position'),('rot','rotation')]):
 s+=f'h[{i}][0]={val("collision_hud_offset_"+typ)};\np.turn.{member}={val("inertion_hud_offset_"+typ)};\n'
for k in ('dist_min','dist_max','stifness','damping'):
 s+=f'c.{k}={val("collision_"+k)};\n'
for k,key in [('turn_scale','iwp_turn_scale'),('turn_return','inertion_tendto_ret_speed')]:
 s+=f'p.{k}={val(key)};\n'
for k,key in [('strafe','strafe'),('forward','move_fb')]:
 for part,suffix in [('rate','transition_time'),('stop','stop_speed_factor'),('reverse','change_dir_speed_factor')]:
  s+=f'p.{k}.{part}={val(key+"_"+suffix)};\n'
s+='''
 }
};
int main(){
 for(int fps:{15,30,60,90,144,240}){
  attachable_hud_item t;t.load();CActor a;
  float dt=1.f/fps;Device.fTimeDelta=dt;
  attachable_hud_item flight;flight.load();
  flight.UpdateIwpMotion(dt,&a,mcJump);
  assert(flight.iwp.Airborne && flight.iwp.AirRotation.x<0 && flight.iwp.AirRotation.x>-6.5f);
  Fmatrix adsJump,hipJump;flight.ApplyIwpMotion(adsJump,0);flight.ApplyIwpMotion(hipJump,1);
  assert(hipJump.rot.x==0 && hipJump.rot.y<0 && hipJump.rot.z<0);
  Fmatrix still;attachable_hud_item baseline;baseline.ApplyIwpMotion(still,0);
  assert(std::abs(adsJump.rot.y-still.rot.y-.3f*hipJump.rot.y)<1e-6f);
  for(int i=0;i<fps;i++)flight.UpdateIwpMotion(dt,&a,mcFall);
  assert(flight.iwp.AirRotation.x>5 && flight.iwp.AirPosition.z>0);
  flight.UpdateIwpMotion(dt,&a,0);
  assert(flight.iwp.LandingTime>0 && !flight.iwp.Airborne && flight.iwp.AirPosition.y<-.01f);
  for(int i=0;i<fps;i++)flight.UpdateIwpMotion(dt,&a,mcLanding2);
  assert(flight.iwp.AirPosition.y<-.059f);
  for(int i=0;i<fps*3;i++)flight.UpdateIwpMotion(dt,&a,0);
  assert(flight.iwp.AirPosition.magnitude()<1e-6f && flight.iwp.AirRotation.magnitude()<1e-5f);
  flight.UpdateIwpMotion(dt,&a,mcFwd);
  assert(flight.iwp.Depth>0 && flight.iwp.Depth<flight.iwp.forward);
  for(int i=0;i<fps*2;i++)flight.UpdateIwpMotion(dt,&a,mcFwd);
  Fmatrix fwd;flight.ApplyIwpMotion(fwd,0);assert(std::abs(fwd.c.z-.0025f)<1e-6f);
  flight.UpdateIwpMotion(dt,&a,mcBack);assert(flight.iwp.Depth>flight.iwp.forward);
  for(int i=0;i<fps*2;i++)flight.UpdateIwpMotion(dt,&a,mcBack);
  Fmatrix back;flight.ApplyIwpMotion(back,0);assert(std::abs(back.c.z-.001f)<1e-6f);
  a.roll=-PI_DIV_4;t.UpdateIwpMotion(dt,&a,0);
  Fmatrix l;t.update_hud_additional(l);assert(l.c.x==-.05f&&l.c.y==-.03f&&l.rot.z<0);
  a.roll=PI_DIV_4;t.UpdateIwpMotion(dt,&a,0);
  Fmatrix r;t.update_hud_additional(r);assert(r.c.x==.03f&&r.c.y==-.01f&&r.rot.z>0);
  a.roll=0;a.fFPCamYawMagnitude=5;
  for(int i=0;i<fps;i++)t.UpdateIwpMotion(dt,&a,mcLStrafe|mcFwd);
  assert(t.iwp.strafe==-1&&t.iwp.forward==1&&std::abs(t.iwp.turn-.9816844f)<.0001f);
  a.fFPCamYawMagnitude=0;
  t.UpdateIwpMotion(dt,&a,0);
  assert(t.iwp.Lateral<t.iwp.strafe && t.iwp.Lateral>=-1.f);
  for(int i=0;i<fps*4;i++)t.UpdateIwpMotion(dt,&a,0);
  assert(std::abs(t.iwp.Lateral)<1.e-6f);
  assert(!t.iwp.strafe&&!t.iwp.forward&&t.iwp.turn<.00001f);
  for(int j:{1,2}){CollisionQuery.v={{{0,0,.1f},j}};Fmatrix m;t.update_hud_additional(m);assert(!t.m_collision_inertia_pos.magnitude());}
  CollisionQuery.v={{{0,0,.1f},0}};float rise=0;
  for(int i=0;i<fps;i++){
   Fmatrix m;t.update_hud_additional(m);
   float z=m.c.y+.4f*std::sin(m.rot.y);
   assert(z+.0006f>=rise&&z<.03446f);rise=z;
  }
  assert(rise>.034f);
  CollisionQuery.v.clear();
  for(int i=0;i<fps;i++){Fmatrix m;t.update_hud_additional(m);}
  assert(!t.m_collision_inertia_pos.magnitude()&&!t.m_collision_inertia_rot.magnitude());
  CollisionQuery.v={{{0,0,.475f},0}};
  for(int i=0;i<fps;i++){Fmatrix m;t.update_hud_additional(m);}
  assert(std::abs(t.m_collision_inertia_rot.x+PI/36)<1e-5f);
  a.roll=-PI_DIV_4;t.UpdateIwpMotion(dt,&a,mcLStrafe);t.item.aim=1;
  Fmatrix ads;t.update_hud_additional(ads);
  assert(ads.c.magnitude()<1.e-8f&&ads.rot.magnitude()>0&&!t.m_collision_inertia_rot_vel.magnitude());
  IwpGameplay::BreathWeight=1;Fmatrix held;t.update_hud_additional(held);
  assert(held.rot.magnitude()<.07f*ads.rot.magnitude()&&held.c.magnitude()<1.e-8f);
  IwpGameplay::BreathWeight=0;
  a.roll=0;t.UpdateIwpMotion(dt,&a,0);t.item.aim=0;t.item.shoot=false;
  Fmatrix knife;t.update_hud_additional(knife);assert(!t.m_collision_inertia_rot.magnitude());
  CollisionQuery.v.clear();std::printf("%d FPS: rise %.3f mm, no ADS translation, breath dampens sway\\n",fps,rise*1000);
 }
}
'''
with tempfile.TemporaryDirectory() as tmp:
 cpp=Path(tmp)/'hud.cpp'
 exe=cpp.with_suffix('')
 cpp.write_text(s)
 subprocess.run(['g++','-std=c++23','-fsanitize=undefined','-fno-sanitize-recover=all','-O1',str(cpp),'-o',str(exe)],check=True)
 subprocess.run([str(exe)],check=True)
