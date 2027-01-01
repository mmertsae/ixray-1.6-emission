"""Check actual knife commands, mark handling and delayed state delivery with a stub actor."""
from pathlib import Path
import subprocess
import tempfile

src = Path(__file__).resolve().parents[2] / "src/xrGame"
knife = (src/"WeaponKnife.cpp").read_text("latin1")
hud = (src/"HudItem.cpp").read_text("latin1")


def part(start, end, body=knife):
    i = body.index(start)
    return body[i:body.index(end, i+len(start))]


cpp = r"""
#include <algorithm>
#include <cassert>
#include <cstdint>
#include <string>
#include <utility>
#include <vector>
using u8 = uint8_t;
using u16 = uint16_t;
using u32 = uint32_t;
enum : u8 {eIdle, eFire, eFire2, eShowing, eHiding, eHidden, eSuicide, eSuicideStop};
enum {kWPN_FIRE=1, kWPN_ZOOM, CMD_START, CMD_STOP=4};
struct motion_marks {
    std::string name;
    using interval = std::pair<float,float>;
    std::vector<interval> intervals;
};
struct Motion { std::vector<motion_marks> marks; };
struct CActor {
    void* active=nullptr;
    int slot=1, next=1;
    bool alive=true, locked=false, PlanningSuicide=false, DeathActionStarted=false;
    float ControlledTimeRemains=0;
    bool g_Alive() const {return alive;}
    bool IsGameplayInputLocked() const {return locked;}
    bool CheckActorVisibilityForController() const {return false;}
    void KillEntity(int) {alive=false;}
    int ID() {return 1;}
    CActor* cast_actor() {return this;}
    CActor& inventory() {return *this;}
    void* ActiveItem() {return active;}
    int GetActiveSlot() {return slot;}
    int GetNextActiveSlot() {return next;}
};
struct Clock {bool paused=false; bool Paused(){return paused;}} Device;
struct World {
    CActor* player=nullptr;
    CActor* CurrentControlEntity(){return player;}
} world;
World& Level(){return world;}
struct Base {
    bool bWorking=true;
    void FireStart(){bWorking=true;}
    void OnMotionMark(u8,const motion_marks&){}
    void OnAnimationEnd(u8){}
    bool Action(u16,u32){return false;}
};
enum class EHudMixType {eNoMix,eMixAll};
struct CWeaponKnife:Base {
    using inherited=Base;
    CActor actor;
    bool attached=true, single=true, player=true, pending=true;
    bool ChainEnabled=true, ChainMarked=false, ChainWindow=false, BlendNextStrike=false;
    bool m_bStopAtEndAnimIsRunning=true, attackStarted=false, attackMotionMarksAvailable=false;
    bool StrikeDelivered=false, WorldAttackPending=false, UseAlt=false;
    u8 state=eFire, next=eFire, m_startedMotionState=eFire, QueuedStrike=eIdle;
    int hits=0, events=0, unexpected=0;
    Motion clip;
    const Motion* m_current_motion_def=&clip;
    CWeaponKnife(){world.player=&actor;actor.active=this;}
    CActor* H_Parent(){return attached?&actor:nullptr;}
    bool ParentIsActor(){return player;}
    bool IsGameTypeSingle(){return single;}
    void SetPending(bool value){pending=value;}
    u8 GetState(){return state;}
    u8 GetNextState(){return next;}
    void StopCurrentAnimWithoutCallback(){m_bStopAtEndAnimIsRunning=false;m_current_motion_def=nullptr;}
    void SwitchState(u8 s){++events;next=s;}
    void FireStart(){if(!pending)++unexpected;}
    void Fire2Start(){FireStart();}
    bool HudAnimationExist(const char*,bool){return false;}
    int PlayHUDMotion(const char*,EHudMixType,u8){return 0;}
    void OnKnifeStrike(u8 s){
        if(!StrikeDelivered && (s==eFire || s==eFire2)){StrikeDelivered=true;++hits;}
    }
    void OnMotionMark(u8,const motion_marks&);
    void OnAnimationEnd(u8);
    bool CanChainStrike();
    bool TryChainStrike();
    bool Action(u16,u32);
    void receive(u8 S,float left,float right){
        state=next=m_startedMotionState=S;
        m_bStopAtEndAnimIsRunning=true;
        m_current_motion_def=&clip;
        clip.marks={{"Left",{{left,2.f}}},{"Right",{}}};
        if(right>=0.f)clip.marks[1].intervals={{right,2.f}};
        StrikeDelivered=false;
""" + part("WorldAttackPending = false;", "switch (S)") + part(
    "attackMotionMarksAvailable = m_current_motion_def", "void CWeaponKnife::switch2_Idle") + """
};
""" + part("void CWeaponKnife::OnMotionMark", "void CWeaponKnife::OnKnifeStrike") + part(
    "void CWeaponKnife::OnAnimationEnd", "bool CWeaponKnife::ConsumeWorldAttack") + part(
    "bool CWeaponKnife::CanChainStrike()", "void CWeaponKnife::UpdateCL()") + part(
    "bool CWeaponKnife::Action(", "void CWeaponKnife::LoadFireParams") + part(
    "constexpr bool ReachedMotionMarkStart", "static_assert", hud) + r"""
void advance(CWeaponKnife& k, float prev, float now, bool end=false){
    for(const auto& m:k.clip.marks){
        for(const auto& i:m.intervals){
            if(ReachedMotionMarkStart(i.first,prev*1.1f,now*1.1f))k.OnMotionMark(k.state,m);
        }
    }
    if(end){
        k.StopCurrentAnimWithoutCallback();
        k.OnAnimationEnd(k.state);
    } else k.TryChainStrike();
}
int main(){
    for(u8 swing:{eFire,eFire2})for(u8 wanted:{eFire,eFire2}){
        float left=swing==eFire?.26f:.48f, right=swing==eFire?.55f:.85f;
        int cmd=wanted==eFire?kWPN_FIRE:kWPN_ZOOM;
        for(int fps:{15,30,60,120,144,240})for(int when:{0,1,2}){
            CWeaponKnife k;k.receive(swing,left,right);
            bool requested=false;
            for(int i=0;i<3*fps && !k.events;++i){
                float prev=float(i)/fps,now=float(i+1)/fps;
                if(!requested && (when==0 || (when==1 && k.StrikeDelivered) || (when==2 && k.ChainWindow))){
                    k.Action(cmd==kWPN_FIRE?kWPN_ZOOM:kWPN_FIRE,CMD_START);
                    for(int n=0;n<10;n++)k.Action(cmd,CMD_START);
                    k.Action(cmd,CMD_STOP);
                    requested=true;
                }
                advance(k,prev,now);
                assert(k.hits==int(now*1.1f>=left));
                assert(k.events==int(requested && now*1.1f>=right));
            }
            assert(k.events==1 && k.next==wanted && k.pending && !k.unexpected);
            assert(!k.TryChainStrike() && k.BlendNextStrike && !k.m_bStopAtEndAnimIsRunning);
            k.Action(cmd,CMD_START);
            assert(k.QueuedStrike==eIdle && k.events==1);
            k.receive(wanted,left,right);
            advance(k,0,3,true);
            assert(k.hits==2 && k.events==2 && k.next==eIdle && !k.bWorking);
        }
        CWeaponKnife stalled;stalled.receive(swing,left,right);
        stalled.Action(cmd,CMD_START);
        advance(stalled,0,2,true);
        assert(stalled.hits==1 && stalled.events==1 && stalled.next==wanted);
        CWeaponKnife single;single.receive(swing,left,right);
        advance(single,0,2,true);
        assert(single.hits==1 && single.next==eIdle && single.events==1);
    }
    for(int fail=0;fail<11;fail++){
        CWeaponKnife k;k.receive(eFire,.26f,.55f);
        k.Action(kWPN_ZOOM,CMD_START);
        assert(k.QueuedStrike==eFire2);
        switch(fail){
            case 0:k.actor.alive=false;break;
            case 1:k.actor.locked=true;break;
            case 2:k.actor.next=2;break;
            case 3:k.actor.active=nullptr;break;
            case 4:k.attached=false;break;
            case 5:k.next=eHiding;break;
            case 6:k.actor.ControlledTimeRemains=1;break;
            case 7:Device.paused=true;break;
            case 8:world.player=nullptr;break;
            case 9:k.actor.PlanningSuicide=true;break;
            case 10:k.actor.DeathActionStarted=true;break;
        }
        assert(!k.TryChainStrike() && k.QueuedStrike==eIdle && !k.events);
        Device.paused=false;
    }
    for(int legacy=0;legacy<5;legacy++){
        CWeaponKnife k;
        k.player=legacy!=0;k.single=legacy!=1;k.ChainEnabled=legacy!=2;
        k.receive(eFire,.26f,legacy==3?-.1f:legacy==4?.1f:.55f);
        assert(!k.ChainMarked);
        k.Action(kWPN_FIRE,CMD_START);
        assert(k.QueuedStrike==eIdle);
    }
}
"""
with tempfile.TemporaryDirectory() as tmp:
    binary = Path(tmp)/"knife"
    subprocess.run(["g++","-std=c++23","-fsanitize=address,undefined","-no-pie",
                    "-x","c++","-","-o",binary],input=cpp.encode(),check=True)
    subprocess.run([binary],check=True)
print("PASS 72 knife chains at 15-240 FPS, long frames, 11 cancellation paths and 5 legacy cases")
