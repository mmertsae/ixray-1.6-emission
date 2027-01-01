"""Check inherited IWP weapon data, projected safemode sights and live C++ damping."""
import functools
import math
from pathlib import Path
import re
import subprocess
import sys
import tempfile

cfg = Path(sys.argv[1]) / "configs"
src = Path(__file__).resolve().parents[2] / "src/xrGame"
sections, parents = {}, {}
def load(file, patch=False):
    current = None
    for raw in file.read_text("latin1").splitlines():
        line = raw.partition(";")[0].strip().lower()
        match = re.match(r"^(!?)\[([^\]]+)\]\s*(?::\s*(.*))?", line)
        if match:
            current = match[2].strip()
            if patch:
                assert match[1] and current in sections, current
            else:
                sections[current] = {}
                parents[current] = [s.strip() for s in (match[3] or "").split(",") if s.strip()]
        elif current and "=" in line:
            k, v = map(str.strip, line.split("=", 1))
            sections[current][k] = v
for f in sorted((cfg / "weapons").glob("*.ltx")):
    load(f)
load(cfg / "mod_system_iwp_weapons.ltx", True)

@functools.lru_cache(None)
def effective(k):
    d = {}
    for p in parents.get(k, []):
        d.update(effective(p))
    d.update(sections.get(k, {}))
    return d

def vec(s):
    v = list(map(float, s.split(",")))
    assert len(v)==3 and all(map(math.isfinite, v))
    return v

base = (cfg/"mod_system_ixray.ltx").read_text("latin1").split("![hud_base]",1)[1].split("![",1)[0]
long_gun = dict(re.findall(r"(?m)^(safemode_hud_offset_\w+)\s*=\s*([^;\n]+)",base))
def projected(pose, px, py, depth, suffix):
    dx,dy,dz = vec(pose["safemode_hud_offset_pos"+suffix])
    rx,ry,rz = vec(pose["safemode_hud_offset_rot"+suffix])
    f = 540 / math.tan(math.radians(26))
    x,y,z = (px-960)*depth/f,(540-py)*depth/f,depth
    def turn(a,b,r):
        return a*math.cos(r)-b*math.sin(r), a*math.sin(r)+b*math.cos(r)
    y,z = turn(y,z,rx)
    z,x = turn(z,x,ry)
    x,y = turn(x,y,rz)
    return 960+f*(x+dx)/(z+dz),540-f*(y+dy)/(z+dz)
for suffix in ("", "_16x9"):
    for pose,points in [
        (long_gun, [(1072,577,.77,557,960),(1410,702,.24,1150,888),(1148,555,.406,731,858)]),
        (effective("wpn_rsh12_hud"),[(1100,596,.53,820,870),(1196,648,.33,994,915)])
    ]:
        for px,py,d,x,y in points:
            u,v = projected(pose,px,py,d,suffix)
            assert abs(x-u)<32 and abs(y-v)<24,(x,y,u,v)
# Unmarked hand_holster profiles are in source seconds. Check every inherited
# variant and keep explicit sight opt-outs intact after resolving parents.
releases = dict(beretta=.367, deagle=.367, hpsa=.367, taurus=.367, rsh12=.467)
enabled = disabled = 0
for section, raw in sections.items():
    data = effective(section)
    hand = data.get("anm_prepare_detector", "").split("_")[0]
    if hand:
        assert float(data.get("iwp_detector_release", ".3")) == releases.get(hand, .3), section
    if "second_aim_enabled" in data:
        if data["second_aim_enabled"] == "true":
            enabled += 1
            assert float(data["second_scope_zoom_factor"]) == 100, section
            sight = effective(data["hud"])
            for prop in ("pos", "rot"):
                for suffix in ("", "_16x9"):
                    vec(sight["second_aim_hud_offset_" + prop + suffix])
        else:
            disabled += int("second_aim_enabled" in raw)
assert (enabled, disabled) == (39, 3)
print("PASS unmarked detector timing, 39 second sights and 3 explicit opt-outs")

for knife in ("wpn_knife", "wpn_knife_m9", "wpn_knife_ots04", "wpn_knife_extreme", "wpn_knife_km2000"):
    weapon = effective(knife)
    assert weapon["iwp_knife_chain"] == "true", knife
    hand = effective(weapon["hud"])
    assert hand["anm_attack"] == "knife_kick1" and hand["anm_attack2"] == "knife_kick2", knife
devices = (cfg/"misc/devices.ltx").read_text("latin1")
overrides = (cfg/"mod_system_ixray.ltx").read_text("latin1")
for device in ("simple", "advanced", "elite", "scientific"):
    header = "[detector_" + device + "_hud]"
    def aliases(text):
        section = text.split(header, 1)[1].split("[", 1)[0]
        return dict(re.findall(r"(?m)^(anm_\w+)\s*=\s*([a-z0-9_]+)", section))
    old, new = aliases(devices), aliases(overrides)
    for suffix in ("", "_16x9"):
        assert new["anm_kick"+suffix] == old["anm_knife_1"+suffix]
        assert new["anm_kick2"+suffix] == old["anm_knife_2"+suffix]
print("PASS both attack aliases on five knives and 16 matching left-hand detector aliases")

count = multi = pistols = 0
for k in sections:
    w=effective(k)
    if "shell_section_0" not in w:
        continue
    count+=1
    h=effective(w["hud"])
    assert h["shell_bone"] and 0 <= float(w["shell_time"]) <= .7,k
    assert max(map(abs,vec(h["shell_point"]))) < .24
    x,y,z=vec(h["iwp_shot_direction"])
    ammo = effective(w["shell_section_0"])
    limits = [vec(",".join(ammo["impulse_random_dir_"+end].split(",")[:3])) for end in ("min","max")]
    if k.startswith("wpn_mdr"):
        assert x > 0.9 and abs(z) < .1 and y > 0
        limits = [(1, .15, .08)] * 2
    for component, left, right in zip((x,y,z),*limits):
        assert math.isclose(component,(left+right)/2,abs_tol=1.e-6),k
    if k.startswith("wpn_pkm"):
        assert x<0 and h["iwp_shell_visual_delay_ms"]=="135"
        assert ammo["visual"].endswith(r"\7_62x54.ogf")
    elif k.startswith("wpn_p90"):
        assert y<0
    elif k.startswith("wpn_fn2000"):
        assert z>x>0
    else:
        assert x>abs(z),k
    if w.get("slot")=="1":
        assert h["safemode_hud_offset_pos"]==h["safemode_hud_offset_pos_16x9"]
        pistols+=1
    if "," in w.get("fire_modes",""):
        assert w.get("snd_firemode") or w.get("snd_changefiremode"),k
        multi+=1
assert (count, multi, pistols)==(340,247,24)
print("PASS 340 casing profiles including inherited sights, 247 selector sounds, 24 pistol setups and estimated sight projections")

weapon=(src/"Weapon.cpp").read_text("latin1")
i=weapon.index("const float Dt =", weapon.index("// Exact critically damped step."))
j=weapon.index("Approach(saved_offs",i)
motion=weapon[i:j]
def block(file, start, end):
    t=(src/file).read_text("latin1")
    i=t.index(start)
    return t[i:t.index(end,i)]
sprint=block("HudItem.cpp","void CHudItem::OnMovementChanged(","bool CHudItem::TryStartSprint()")
breath=block("Actor.cpp","const bool Hold = Requested &&","if (Hold)\n")
selector=block("WeaponMagazined.cpp","void CWeaponMagazined::PlaySelectorSound()", "void CWeaponMagazined::switch2_FireMode()")
code=r"""
#include <algorithm>
#include <cassert>
#include <cmath>
#include <string>
constexpr float EPS_S=1e-7f,EPS=1e-5f;
struct Fvector{
 float x=0;
 Fvector& sub(Fvector a,Fvector b){x=a.x-b.x;return *this;}
 Fvector& mad(Fvector a,Fvector b,float k){x=a.x+b.x*k;return *this;}
 Fvector& mad(Fvector a,float k){x+=a.x*k;return *this;}
 Fvector& mul(float k){x*=k;return *this;}
 bool similar(Fvector a,float t){return std::abs(x-a.x)<t;}
 void set(Fvector a){x=a.x;}
 Fvector& set(float,float,float){return *this;}
} zero_vel;
struct {float fTimeDelta; bool Paused(){return false;}} Device;
void tick(float target,Fvector& value,Fvector& speed,float dt){
 Device.fTimeDelta=dt;float factor=dt*6.5f;
"""+motion+r"""
 Approach(value,speed,Fvector{target});
}
enum {eIdle,eSprintStart,eSprintEnd,eHiding,ACTOR_HEIGHT,sm_2D};
namespace ACTOR_DEFS {enum EMoveCommand{mcSprint=1};}
namespace EAnimationsFlags {enum {af_sprint_in_out};}
namespace ESoundsFlags {enum {sf_changefiremode};}
bool IsGameTypeSingle(){return true;}
struct Flags {bool test(int){return true;}};
struct CHudItem {
 bool weapon=true,m_bSwitchSprint=true,m_bStopAtEndAnimIsRunning=false;
 Flags m_eAnimationsFlags;
 int next=eSprintStart,events=0;
 bool WpnCanShoot(){return weapon;}
 bool IsZoomed(){return false;}
 int GetNextState(){return next;}
 void SwitchState(int n){events++;next=n;}
 void PlayAnimIdle(){events++;}
 void ResetSubStateTime(){}
 void TryStartSprint(){events++;}
 void OnMovementChanged(ACTOR_DEFS::EMoveCommand);
};
"""+sprint+r"""
struct Sound {
 int count=0;
 bool valid=true,playing=false;
 bool _handle(){return valid;}
 bool is_playing(){return playing;}
 void stop(){playing=false;}
 void play_at_pos(void*,Fvector,int){++count;playing=true;}
};
struct Actor{
 bool HoldingBreath=false,BreathExhausted=false;
 Sound BreathIn,BreathOut;
 bool g_Alive(){return true;}
 void tick(bool Requested){
"""+breath+r"""
 }
};
struct CWeaponMagazined {
 bool m_sounds_enabled=true,gl=false;
 bool ParentIsActor(){return true;}
 bool IsGrenadeLauncherAttached(){return gl;}
 Flags m_eSoundsFlags;
 struct {bool available=false;bool FindSoundItem(const char*,bool){return available;}}m_sounds;
 int plays=0;
 std::string last;
 int get_LastFP(){return 0;}
 void PlaySound(const char* s,int){plays++;last=s;}
 void PlaySelectorSound();
};
"""+selector+r"""
int main(){
 for(int fps:{15,30,60,90,144,240}){
  Fvector x,v;
  for(int j=0;j<fps*3;++j){
   tick((j/(1+fps/12))%2,x,v,1.f/fps);
   assert(x.x>=-EPS && x.x<=1+EPS && std::abs(v.x)<15);
  }
  tick(1,x,v,0.f);
  tick(1,x,v,.35f);
  assert(x.x>.999f && x.x<1.001f);
  for(int j=0;j<fps;++j)tick(0,x,v,1.f/fps);
  assert(x.x==0 && v.x==0);
 }
 CHudItem gun;
 for(int state:{eSprintStart,eSprintEnd}){
  gun.next=state;
  for(int i=0;i<100;++i)gun.OnMovementChanged(ACTOR_DEFS::EMoveCommand(i%2));
  assert(gun.events==0 && gun.next==state);
 }
 gun.weapon=false;gun.next=eSprintStart;
 gun.OnMovementChanged(ACTOR_DEFS::EMoveCommand(0));
 assert(gun.events==1 && gun.next==eSprintEnd);
 Actor actor;
 for(int i=0;i<500;++i)actor.tick(true);
 assert(actor.BreathIn.count==1 && actor.BreathOut.count==0);
 actor.BreathExhausted=true;actor.tick(true);actor.tick(false);
 assert(!actor.BreathIn.playing && actor.BreathOut.count==1);
 actor.BreathExhausted=false;actor.BreathIn.valid=false;actor.tick(true);
 assert(actor.BreathIn.count==1 && !actor.BreathOut.playing);
 CWeaponMagazined gun2;
 gun2.PlaySelectorSound();
 assert(gun2.plays==1 && gun2.last=="sndChangeFiremode");
 gun2.gl=true;gun2.PlaySelectorSound();
 assert(gun2.plays==2 && gun2.last=="sndChangeFiremode");
 gun2.m_sounds.available=true;gun2.PlaySelectorSound();
 assert(gun2.plays==3 && gun2.last=="sndChangeFiremodeGL");
}
"""
with tempfile.TemporaryDirectory() as tmp:
    path=Path(tmp)/"weapon_test"
    subprocess.run(["g++","-std=c++20","-fsanitize=undefined,address","-no-pie","-x","c++","-","-o",path],input=code.encode(),check=True)
    subprocess.run([path],check=True)
print("PASS ADS reversals, long frames, sprint animation guards, breath edges and fire selector fallback")
