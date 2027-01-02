"""Compile action code with small engine doubles. Optionally read original IWP OMF tracks."""
from pathlib import Path
from math import isclose, dist
import argparse
import re
import subprocess
import tempfile
import xml.etree.ElementTree as ET

from omf_2702 import motions, translations

ROOT = Path(__file__).resolve().parents[2]


def fragment(file, begin, end):
    source = (ROOT / "src/xrGame" / file).read_text("latin1")
    start = source.index(begin)
    return source[start:source.index(end, start+len(begin))]


def hud(data):
    for suffix, aspect, width in [("", 1, 26), ("_16", .75, 20)]:
        tree = ET.fromstring((data / f"configs/ui/maingame{suffix}.xml").read_text("cp1251"))
        icons = [e for e in tree.iter() if e.tag.startswith("indicator_")]
        for boost in [False, True]:
            row = [e for e in icons if e.tag.startswith("indicator_booster_") == boost]
            assert len(row) == (8 if boost else 13)
            centers = []
            for e in row:
                x, y, w, h = (float(e.attrib[k]) for k in ("x", "y", "width", "height"))
                assert isclose(w, .8 * (width if boost else 28 * aspect))
                assert isclose(h, .8 * (33 if boost else 28))
                centers.append(x+w/2)
                if boost:
                    text = e.find("text")
                    assert text.attrib["align"] == "c" and 666+22.4 < y+float(text.attrib["y"]) < y
            assert isclose(sum(centers)/len(row), 512)
            assert all(isclose(b-a, (44 if boost else 27)*aspect) for a,b in zip(centers, centers[1:]))
        icon = tree.find(".//invincible_static")
        assert isclose(float(icon.attrib["height"]), 28*1.2)
        assert isclose(float(icon.attrib["width"]), 28*aspect*1.2)
    devices = (data / "configs/misc/devices.ltx").read_text("cp1251")
    for phase in ("start", "idle", "end"):
        for suffix in ("", "_16x9"):
            aliases = re.findall(rf"(?m)^anm_bolt_{phase}{suffix}\s*=\s*(\w+)", devices)
            assert len(aliases) == 4, aliases
    print("PASS 2703 HUD size and centering, timer clearance, 24 detector throw aliases")


def tracks(path):
    for file in sorted(path.rglob("*.omf")):
        if file.stem.startswith("wpn_hand_"):
            continue
        for bones, clip, marks, frames, speed, stream in motions(file):
            if not re.search("misfire|reviv|jammed|unjam", clip):
                continue
            for bone, positions in translations(stream, bones, frames):
                if bone not in ("shell", "patron", "gilza"):
                    continue
                if max(max(c)-min(c) for c in zip(*positions)) <= .07:
                    continue
                if any(dist(a,b) > .011 for a,b in zip(positions, positions[1:])):
                    yield file.stem, clip, tuple(positions)


def run(animations):
    # Use the same mark gate, reverse phase, bolt latch and lateral step logic as xrGame.
    cpp = r"""
#include <algorithm>
#include <cassert>
#include <cmath>
#include <iostream>
#include <string>
#include <vector>
using u8 = unsigned char;
using u16 = unsigned short;
using u32 = unsigned;
bool sp=true;
bool IsGameTypeSingle(){return sp;}
struct {u32 dwTimeGlobal=1000;} Device;
enum {eIdle,eHiding,eShowing,eThrowStart,eReady,eThrow,eDeviceSwitch};
enum {kWPN_FIRE=5,kWPN_ZOOM=7,CMD_START=1,CMD_STOP=2};
struct Inventory {
    bool menu=false; int next=1; void* item;
    void* ActiveItem(){return item;}
    bool BlocksHandsInMenu(){return menu;}
    int GetActiveSlot(){return 1;}
    int GetNextActiveSlot(){return next;}
};
enum {eHidden=12,ePrepareDetector,eClimb};
constexpr int eReal=0, mcClimb=1, mcSprint=2, mcFwd=4, mcLStrafe=8, mcRStrafe=16, mcCrouch=32;
constexpr float EPS=0.00001f;
struct Hands {
    int state=eIdle, next=eIdle;
    bool ready=true,pending=false;
    Hands* cast_hud_item(){return this;}
    int GetState(){return state;}
    int GetNextState(){return next;}
    bool HudItemData(){return ready;}
    bool IsPending(){return pending;}
};
using PIItem=Hands*;
struct MenuInventory {
    bool menu=false; Hands* item;
    PIItem ActiveItem(){return item;}
    bool BlocksHandsInMenu(){return menu;}
    int GetActiveSlot(){return 1;}
    int GetNextActiveSlot(){return 1;}
};
struct Owner {
    Inventory inv;
    void* device;
    bool HUDview(){return true;}
    bool IsTalking(){return false;}
    int GetMovementState(int){return 0;}
    Owner* HudAnimator(){return this;}
    bool IsAnyAnimatorActive(){return false;}
    void* GetDevice(bool){return device;}
    bool g_Alive(){return true;}
    Inventory& inventory(){return inv;}
} owner;
Owner* Actor(){return &owner;}
struct CMissile {
    bool m_constpower=false,m_bUseAltThrow=false,m_throw=false,SuicideThrow=false;
    bool m_fake_missile=true, bolt=true; int state=eThrow, next=eThrow, stopped=0;
    bool cast_bolt(){return bolt;}
    bool IsPending(){return state!=eIdle;}
    int GetNextState(){return next;}
    int GetState(){return state;}
    void SwitchState(int s){next=s;}
    void StopCurrentAnimWithoutCallback(){++stopped;}
    Owner* H_Parent(){return &owner;}
    bool ThrowAction(u16,u32);
};
struct Mark {std::string name; std::vector<std::pair<float,float>> intervals;};
struct Def {std::vector<Mark> marks;};
struct Flags {
    unsigned value=0;
    bool test(unsigned mask){return value&mask;}
    void set(unsigned mask,bool yes){if(yes)value|=mask;else value&=~mask;}
};
struct CHudItem {
    int state=eDeviceSwitch,next=eDeviceSwitch,plays=0;
    u32 DeviceAction=1,m_dwMotionStartTm=1000;
    bool m_bStopAtEndAnimIsRunning=true;
    Flags m_eDevicesFlags;
    float MotionMarkRate=1,ActionStartOffset=0,offset=-1;
    Def* m_current_motion_def;
    int GetState(){return state;}
    int GetNextState(){return next;}
    bool HudItemData(){return true;}
    void PlayAnimDeviceSwitch(){offset=ActionStartOffset;++plays;}
    bool RepeatDeviceAction(u32,CHudItem*);
};
""" + fragment("Missile.cpp", "bool CMissile::ThrowAction", "void  CMissile::UpdateFireDependencies_internal") + fragment(
        "HudItem.cpp", "bool CHudItem::RepeatDeviceAction", "void CHudItem::PlayAnimDeviceSwitch") + r"""
struct Vec {
    float x=0,y=0,z=0;
    float square_magnitude(){return x*x+y*y+z*z;}
    void sub(Vec a, Vec b){x=a.x-b.x;y=a.y-b.y;z=a.z-b.z;}
};
using Fvector=Vec;
struct Fmatrix{Vec c;};
constexpr float SAMPLE_SPF=1.f/30;
struct Track {
    std::vector<Vec> p;
    bool LL_GetMotionBoneTransform(int,float t,int,Fmatrix& out){out.c=p.at(std::lround(t*30));return true;}
};
int release(Track* Model){
    int Bone=1,Id=1,Frames=Model->p.size(),JamBone=0;
    float JamTime=0,Rate=1;
    Vec zero_vel;
    for(int pass=0;pass<1;pass++){
""" + fragment("player_hud.cpp", "Fmatrix Prev;\n\t\tif (!Model->LL_GetMotionBoneTransform", "\n\t}\n}\n\nbool player_hud::ShellMotion").replace(
        "return;", "return std::lround(JamTime*30);") + r"""
    }
    return -1;
}
struct Detector : Hands {
    bool HideAfterDraw=false,RestoreAfterMenu=false,WaitForRightHand=false,m_bNeedActivation=false;
    MenuInventory* m_pInventory;
    int shows=0,hides=0;
    Owner* H_Parent(){return &owner;}
    bool CheckCompatibilityInt(Hands*,void*){return true;}
    void ShowDetector(bool){state=next=eShowing;++shows;}
    void HideDetector(bool,bool=false){state=next=eHiding;++hides;}
    void update(){
        using CHudItem=Hands;
""" + fragment("CustomDevice.cpp", "if (IsGameTypeSingle() && H_Parent() == Actor() && Actor()->GetDevice(true) == this)",
               "\n\tif (m_bNeedActivation)") + r"""
    }
    void toggle(){
        using CHudItem=Hands;
""" + fragment("CustomDevice.cpp","if (!m_pInventory || m_pInventory->BlocksHandsInMenu())", "if (NextState >= eHandThrowStart") + r"""
    }
};
void test_detector(){
    Hands hand;MenuInventory inv{false,&hand};Detector d;
    owner.device=&d;d.m_pInventory=&inv;
    d.state=d.next=eHidden;d.WaitForRightHand=true;
    hand.ready=false;d.update();assert(!d.shows);
    hand.ready=true;hand.pending=true;d.update();assert(!d.shows);
    hand.pending=false;d.update();assert(d.shows==1);
    d.toggle();assert(d.HideAfterDraw);
    d.toggle();assert(!d.HideAfterDraw);
    d.toggle();d.update();assert(!d.hides);
    hand.pending=true;d.state=d.next=eIdle;d.update();assert(!d.hides);
    hand.pending=false;d.update();d.update();assert(d.hides==1);
    d.state=d.next=eIdle;inv.menu=true;d.update();d.update();
    assert(d.hides==2 && d.RestoreAfterMenu);
    d.state=d.next=eHidden;d.update();assert(d.shows==1);
    inv.menu=false;hand.pending=true;d.update();assert(d.shows==1);
    hand.pending=false;d.update();d.update();assert(d.shows==2 && !d.RestoreAfterMenu);
}
float sprint(float x,float y){
    using std::abs;
    struct {float x,y;} leftStickThreshold{x,y};
    bool allow=""" + fragment("Actor_Movement.cpp", "(abs(leftStickThreshold.x) <=", " && CanRun()") + r""";
    if(!allow)return 0;
    int mstate_real=mcFwd | mcSprint | (x<0?mcLStrafe:x>0?mcRStrafe:0);
    float scale=1/std::hypot(x,y),m_fRun_StrafeFactor=.6f,m_fWalk_StrafeFactor=.8f;
    bool bAccelerated=true;
""" + fragment("Actor_Movement.cpp", "if (mstate_real&(mcLStrafe|mcRStrafe) && !(mstate_real&mcCrouch))", "if (ControlledTimeRemains > 0 || SuicideNow") + r"""
    return scale*std::hypot(x,y);
}
int main(){
    test_detector();
    assert(sprint(0,1)==1);
    for(float x:{-1.f,1.f}){
        assert(std::abs(sprint(x,1)-.9f)<EPS);
        assert(!sprint(x,0) && !sprint(x,-1));
        sp=false;assert(!sprint(x,1));sp=true;
    }
    for(int i=0;i<64;i++){
        CMissile b;
        owner.inv.item=&b;
        b.m_throw=!(i&1);b.bolt=!(i&2);b.m_fake_missile=!(i&4);
        owner.inv.menu=i&8;owner.inv.next=(i&16)?2:1;b.SuicideThrow=i&32;
        assert(b.ThrowAction(kWPN_ZOOM,CMD_START)==(i==0));
        assert(b.stopped==(i==0));
        if(i){assert(b.m_throw==!(i&1)); continue;}
        assert(!b.m_constpower && !b.m_throw && b.next==eThrowStart);
        assert(!b.ThrowAction(kWPN_FIRE,CMD_START) && b.stopped==1);
    }
    owner.inv={};
    CMissile b;owner.inv.item=&b;b.m_throw=true;b.state=b.next=eShowing;
    assert(b.ThrowAction(kWPN_FIRE,CMD_START) && b.m_constpower && b.m_throw);
    for(float contact:{.4f,.6f}) for(float rate:{.8f,1.f,1.1f}) for(int ms:{0,100,400,800}){
        Def d{{Mark{"Left",{{contact,1.3f}}}}};
        CHudItem a,c;a.m_current_motion_def=c.m_current_motion_def=&d;
        a.MotionMarkRate=c.MotionMarkRate=rate;
        Device.dwTimeGlobal=1001+unsigned(1000*contact/rate)+ms;
        c.m_eDevicesFlags.value=1;
        assert(a.RepeatDeviceAction(1,&c) && !a.plays && !c.plays);
        c.m_eDevicesFlags.value=0;
        assert(a.RepeatDeviceAction(4,&c) && !a.plays && !c.plays);
        assert(a.RepeatDeviceAction(1,&c) && a.plays==1 && c.plays==1);
        assert(a.offset==c.offset && a.offset>=0 && a.offset<=contact/rate-.1f);
        if(!ms) assert(a.offset>0);
        assert(a.ActionStartOffset==0 && a.RepeatDeviceAction(1,&c) && a.plays==1);
    }
    int count;
    while(std::cin>>count){
        Track track;
        for(int i=0;i<count;i++){Vec v;std::cin>>v.x>>v.y>>v.z;track.p.push_back(v);}
        std::cout << release(&track) << '\n';
    }
}
"""
    samples = list(tracks(animations)) if animations else []
    data = "".join(str(len(p))+"\n"+"".join(f"{x} {y} {z}\n" for x,y,z in p) for _,_,p in samples)
    with tempfile.TemporaryDirectory() as folder:
        binary = Path(folder) / "actions"
        subprocess.run(["g++","-std=c++23","-fsanitize=address,undefined","-no-pie","-x","c++","-","-o",binary],
                       text=True,input=cpp,check=True)
        result = subprocess.run([binary],text=True,input=data,stdout=subprocess.PIPE,check=True)
    print("PASS detector startup, hide, menu, diagonal sprint, 64 throw gates, redraw, duplicate input and 24 paired device replays")
    if animations:
        frames = [int(v) for v in result.stdout.split()]
        assert len(frames) == len(samples) == 66
        expected = dict(ak74=18,pm=34,mdr=18,g36=16,winchester1300=6,protecta=-1)
        for (weapon, clip, _),frame in zip(samples,frames):
            key = weapon.removeprefix("wpn_").removesuffix("_hud_animation")
            if key in expected:
                assert frame == expected[key], (weapon,clip,frame)
        assert frames.count(-1) == 1
        print("PASS 65 release candidates and one reset-only track in local OMF coordinates")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("data",type=Path)
    parser.add_argument("animations",type=Path,nargs="?")
    args = parser.parse_args()
    hud(args.data)
    run(args.animations)

