"""Run production reload transitions and material lookup with controllable input."""
from pathlib import Path
from tempfile import TemporaryDirectory
import subprocess

root = Path(__file__).resolve().parents[2]/"src/xrGame"
def extract(path, start, end):
    s = (root / path).read_text(encoding="latin1")
    return s[s.index(start):s.index(end, s.index(start))]

reload = extract("WeaponMagazined.cpp", "void CWeaponMagazined::BeginReloadTail(", "void CWeaponMagazined::OnStateSwitch")
press = extract("WeaponMagazined.cpp", "if ((flags & CMD_STOP) && ReloadFollowUp", "if (inherited::Action(cmd, flags))")
sounds = extract("Actor_Movement.cpp", "void CActor::PlayJumpSound(", "void CActor::g_cl_ValidateMState")
src = r"""
#include <cassert>
#include <string>
#include <cstring>
#include <cmath>
#include <vector>
#include <map>
#include <utility>
using u8=unsigned char;
using u16=unsigned short;
using shared_str=std::string;
enum EGameActions {kNOTBINDED, kSPRINT_TOGGLE, kWPN_FIRE, kWPN_ZOOM};
enum {eReload=5,eIdle,eHidden,CMD_START=1,CMD_STOP=2,sm_2D};
namespace ACTOR_DEFS {enum EMovementStates{eWishful}; enum EMoveCommand{mcSprint=1};}
struct Fvector{} zero_vel;
struct SGameMtl{std::string m_Name;};
struct Library {
 SGameMtl surface;
 int CountMaterial(){return 1;}
 SGameMtl* GetMaterialByIdx(int id){assert(!id);return &surface;}
} GMLib;
struct Sound {
 int plays=0;
 void play_no_feedback(void*,int,int,Fvector*){++plays;}
};
using SurfaceSounds=std::map<shared_str,Sound>;
struct CActor {
 bool alive=true, held[4]{}, sprint=false, holdMode=true, locked=false;
 bool UseHeldWeaponSprint(){return holdMode;}
 bool IsGameplayInputLocked(){return locked;}
 int GetMovementState(int){return sprint;}
 auto& inventory(){return *this;}
 int GetNextActiveSlot(){return 1;}
 int GetActiveSlot(){return 1;}
 bool IsActionKeyPressedInGame(EGameActions a){return held[a];}
 void SetMovementState(int,int,bool v){sprint=v;}
 bool g_Alive(){return alive;}
 bool HUDview(){return true;}
 Fvector Position(){return {};}
 u16 index=0;
 auto& material(){return *this;}
 u16 last_material_idx(){return index;}
 void PlayJumpSound(SurfaceSounds&);
};
""" + sounds + r"""
#define READ_IF_EXISTS(settings,type,section,key,otherwise) values[key]
#define _valid(x) std::isfinite(x)
struct Mark{std::vector<std::pair<float,float>> intervals;std::string name="Right";};
struct {bool Paused(){return false;}} Device;
struct Settings {
 float r_float(std::string,const char* key){return data->at(key);}
 bool line_exist(const char*,const char* key){return data->count(key);}
 std::map<std::string,float>* data;
 template <typename T> T read_if_exists(std::string,const char* key,T fallback){return data->count(key)?data->at(key):fallback;}
};
struct Motion{std::vector<Mark> marks;};
struct CWeaponMagazined {
 bool m_bStopAtEndAnimIsRunning=true,m_bTriStateReload=false,m_bAmmoInChamber=false,bMisfireReload=false;
 bool FirePressedDuringReload=false,grenade=false,zoom=false,active=true;
 float ReloadTailMs=0,MotionMarkRate=1;
 bool m_bIsReloaded=true;
 u16 ReloadFollowUp=u16(-1);
 unsigned m_startedMotionState=eReload,iAmmoChamberElapsed=0,m_dwMotionEndTm=2100,m_dwMotionStartTm=100,m_dwMotionCurrTm=100;
 int state=eReload,next=eReload,ends=0,action=0;
 struct {int MagazineElapsed=3;} AmmoElapsed;
 std::map<std::string,float> values{{"end_reload_time",.50f},{"reload_time",1.f},{"reload_empty_time",1.8f},
    {"end_misfire_time",.25f},{"end_gl_reload_time",.75f},{"reload_g_time",1.f}};
 CActor actor;
 Motion motion, *m_current_motion_def=&motion;
 CActor* ReloadActor(){return active?&actor:nullptr;}
 bool IsGrenadeMode(){return grenade;}
 bool IsZoomed(){return zoom;}
 int GetState(){return state;}
 int GetNextState(){return next;}
 void Action(int key,int flags){assert(flags==CMD_START && !action);action=key;}
 void StopCurrentAnimWithoutCallback(){m_bStopAtEndAnimIsRunning=false;}
 void OnAnimationEnd(int s){assert(s==eReload && !m_bStopAtEndAnimIsRunning);next=eIdle;++ends;}
 Settings settings{&values},*pSettings=&settings;
 std::string cNameSect(){return "test";}
 bool ReloadSprintQueued=false;
 bool WantsReloadSprint(CActor*) const;
 bool WpnCanShoot(){return true;}
 bool Input(u16 cmd,u16 flags){
""" + press + r"""
  return false;
 }
 void BeginReloadTail(bool);
 bool TryFinishReloadTail(u16);
 void ResumeAfterReload(u8);
};
""" + reload + r"""
int main(){
 for(auto key:{kSPRINT_TOGGLE,kWPN_FIRE,kWPN_ZOOM}){
  for(int test=0;test<6;++test){
   CWeaponMagazined w;
   w.motion.marks.push_back({{{1.625f,1.7f}}});
   w.BeginReloadTail(false);
   assert(w.ReloadTailMs==1625);
   w.FirePressedDuringReload=key==kWPN_FIRE;
   w.actor.held[key]=true;
   w.m_dwMotionCurrTm=1724;
   assert(!w.TryFinishReloadTail(kNOTBINDED));
   w.m_dwMotionCurrTm++;
   w.actor.held[key]=false;
   assert(!w.TryFinishReloadTail(kNOTBINDED));
   w.actor.held[key]=true;
   assert(w.TryFinishReloadTail(kNOTBINDED));
   assert(!w.TryFinishReloadTail(kNOTBINDED) && w.ends==1);
   w.state=eIdle;
   if(test==1)w.actor.held[key]=false;
   if(test==2)w.next=eHidden;
   if(test==3)w.active=false;
   if(test==4)w.actor.alive=false;
   if(test==5)w.state=eHidden;
   w.ResumeAfterReload(w.state);
   w.ResumeAfterReload(eIdle);
   assert(w.actor.sprint==(!test && key==kSPRINT_TOGGLE));
   assert(w.action==((test || key==kSPRINT_TOGGLE)?0:int(key)));
  }
 }
 CWeaponMagazined w;
 w.m_bTriStateReload=true;w.BeginReloadTail(false);assert(!w.ReloadTailMs);
 w.BeginReloadTail(true);assert(w.ReloadTailMs==1500);
 w.m_bTriStateReload=false;w.AmmoElapsed.MagazineElapsed=0;
 w.BeginReloadTail(false);assert(!w.ReloadTailMs);
 w.motion.marks.push_back({{{.75f,1.98f}},"Right"});
 w.BeginReloadTail(false);assert(w.ReloadTailMs==1800);
 w.bMisfireReload=true;w.BeginReloadTail(false);assert(w.ReloadTailMs==1750);
 w.bMisfireReload=false;w.grenade=true;w.BeginReloadTail(false);assert(w.ReloadTailMs==1250);
 w.actor.held[kWPN_FIRE]=true;w.m_dwMotionCurrTm=2000;
 assert(!w.TryFinishReloadTail(kNOTBINDED));
 w.values.erase("reload_g_time");
 w.BeginReloadTail(false);assert(w.ReloadTailMs==1250);
 w.values["end_gl_reload_time"]=NAN;
 w.BeginReloadTail(false);assert(!w.ReloadTailMs);
 // PKM 339 frames at 1.15x, early config gate 4.3 s, real Right at 7.044 s.
 CWeaponMagazined pkm;
 pkm.values["reload_time"]=4.3f;pkm.values["end_reload_time"]=.55f;
 pkm.MotionMarkRate=1.15f;pkm.m_dwMotionEndTm=9926;
 pkm.motion.marks.push_back({{{8.1f,11.3f}}});
 pkm.BeginReloadTail(false);assert(pkm.ReloadTailMs==9276);
 pkm.values.erase("end_reload_time");
 pkm.BeginReloadTail(false);assert(pkm.ReloadTailMs==7044);
 pkm.m_dwMotionCurrTm=7144;pkm.m_bIsReloaded=false;
 assert(!pkm.TryFinishReloadTail(kSPRINT_TOGGLE) && !pkm.ends);
 pkm.m_bIsReloaded=true;assert(pkm.TryFinishReloadTail(kSPRINT_TOGGLE));
 for(int test=0;test<7;test++){
  CWeaponMagazined q;
  q.actor.holdMode=false;
  if(test==2)q.values["reload_time"]=8.f;
  if(test==3)q.values.erase("end_reload_time");
  if(test==4)q.actor.sprint=true;
  q.motion.marks.push_back({{{1.95f,1.98f}},"Left"});
  q.motion.marks.push_back({{{.75f,1.f}}});
  q.BeginReloadTail(false);
  assert(q.ReloadTailMs==(test==2?0.f:test==3?1000.f:1500.f));
  if(test==5)q.m_dwMotionCurrTm=1600;
  assert(q.Input(kSPRINT_TOGGLE,CMD_START));
  q.Input(kSPRINT_TOGGLE,CMD_STOP);
  if(test==1)q.Input(kSPRINT_TOGGLE,CMD_START);
  if(test==6)q.actor.locked=true;
  bool expect=test!=1 && test!=4 && test!=6;
  assert(!q.TryFinishReloadTail(kNOTBINDED));
  q.m_dwMotionCurrTm=test==3?1100:1600;
  bool cut=q.TryFinishReloadTail(kNOTBINDED);
  assert(cut==(expect&&test!=2&&test!=5));
  assert(q.ends==(expect&&test!=2));
  q.state=q.next=eIdle;
  q.ResumeAfterReload(eIdle);
  assert(q.actor.sprint==expect && !q.ReloadSprintQueued);
 }
 CActor a;
 SurfaceSounds s{{"default",{}},{"wood",{}},{"metal_thin",{}},{"metal_plate",{}}};
 for(int i=0;i<80;i++){
  GMLib.surface.m_Name="materials\\metal_plate"; a.PlayJumpSound(s);
  GMLib.surface.m_Name="metal_pipe"; a.PlayJumpSound(s);
  GMLib.surface.m_Name="tree_trunk"; a.PlayJumpSound(s);
  GMLib.surface.m_Name="other"; a.PlayJumpSound(s);
 }
 for(auto& entry:s)assert(entry.second.plays==80);
 a.index=65535;a.PlayJumpSound(s);assert(s["default"].plays==81);
 a.alive=false;a.PlayJumpSound(s);assert(s["default"].plays==81);
}
"""
with TemporaryDirectory() as folder:
    exe = Path(folder)/"interrupts"
    subprocess.run(["g++","-std=c++20","-fsanitize=address,undefined","-fno-omit-frame-pointer","-no-pie","-x","c++","-","-o",exe],input=src.encode(),check=True)
    subprocess.run([exe],check=True)
print("PASS reload keys, toggle queue, second press, held and released inputs, GL, jam, cancellation and material lookup")
