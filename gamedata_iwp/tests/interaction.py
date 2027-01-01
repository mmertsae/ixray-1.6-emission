"""Exercise the input stack, Left mark, fallback and shared hand projection under ASan/UBSan."""
from pathlib import Path
import subprocess
import sys
import tempfile

root = Path(sys.argv[1] if len(sys.argv) > 1 else ".") / "src"

def read(name):
    return (root / name).read_bytes().decode("latin1").replace("\r", "")

def block(text, signature):
    start = text.index(signature)
    depth = 0
    for pos in range(text.index("{", start), len(text)):
        depth += (text[pos] == "{") - (text[pos] == "}")
        if not depth:
            return text[start:pos + 1] + "\n"
    raise AssertionError(signature)

input_cpp = read("xrEngine/Xr_input.cpp")
tutorial = read("xrGame/ui/UIGameTutorial.cpp")
hud = read("xrGame/HudItem.cpp")
camera = read("xrGame/ActorCameras.cpp")
toggle = block(read("xrGame/CustomDevice.cpp"), "void CCustomDevice::ToggleDetector(")
prepare = block(toggle, "if (!itm->IsPending()")
assert "ePrepareDetector" in prepare and "eShowing" not in prepare
assert "m_pStoredInputReceiver" not in tutorial and tutorial.count("= ForwardTarget()") + tutorial.count("? ForwardTarget()") == 14

src = r"""
#include <algorithm>
#include <cassert>
#include <cmath>
#include <cstdio>
#include <string>
#include <vector>
using u32 = unsigned;
template<class T> using xr_vector = std::vector<T>;
struct IInputReceiver {
    int moves=0, keys=0;
    virtual ~IInputReceiver() = default;
    virtual void IR_OnMouseMove(int x,int y){moves+=x+y;}
    virtual void IR_OnKeyboardPress(int){++keys;}
    virtual void IR_OnActivate(){}
    virtual void IR_OnDeactivate(){}
};
struct CInput {
    xr_vector<IInputReceiver*> cbStack;
    IInputReceiver* ReceiverBelow(const IInputReceiver*,const IInputReceiver*) const;
    void iRelease(IInputReceiver*);
} input, *pInput=&input;
struct CUISequencer : IInputReceiver {
    bool grab=false, active=true, consume=false, close=false;
    bool IsActive(){return active;}
    bool GrabInput(){return grab;}
    bool ButtonPress(int){if(close){active=false;input.iRelease(this);}return !consume;}
    IInputReceiver* ForwardTarget();
    void IR_OnMouseMove(int,int) override;
    void IR_OnKeyboardPress(int) override;
} *g_tutorial=nullptr,*g_tutorial2=nullptr;
"""
src += block(input_cpp, "void CInput::iRelease(")
src += block(input_cpp, "IInputReceiver* CInput::ReceiverBelow(")
for callback in ["IInputReceiver* CUISequencer::ForwardTarget", "void CUISequencer::IR_OnMouseMove", "void CUISequencer::IR_OnKeyboardPress"]:
    src += block(tutorial, callback)
src += r"""
void test_intro(){
    IInputReceiver dummy, level, menu;
    for(int trial=0;trial<1000;++trial){
        level.moves=level.keys=0;
        CUISequencer current;
        g_tutorial=&current;
        g_tutorial2=new CUISequencer;
        g_tutorial2->grab=true;
        // A game intro is separate from the two scripted tutorial pointers.
        IInputReceiver* intro=new IInputReceiver;
        input.cbStack={&dummy,&level,intro,&current};
        current.IR_OnMouseMove(3,5);
        assert(intro->moves==8 && !level.moves);
        input.iRelease(intro);
        delete intro;
        current.IR_OnMouseMove(3,5);
        assert(level.moves==8);
        level.moves=0;
        input.cbStack={&dummy,&level,g_tutorial2,&current};
        current.IR_OnMouseMove(1,2);
        assert(level.moves==3);
        input.iRelease(g_tutorial2);
        delete g_tutorial2;
        g_tutorial2=nullptr;
        current.IR_OnMouseMove(2,3);
        assert(level.moves==8);
        current.grab=true;
        current.IR_OnMouseMove(1,2);
        assert(level.moves==8);
        current.grab=false;
        input.cbStack.push_back(&menu);
        assert(current.ForwardTarget()==&level);
        input.iRelease(&menu);
        current.consume=true;
        current.IR_OnKeyboardPress(1);
        assert(level.keys==0);
        current.consume=false;
        current.IR_OnKeyboardPress(1);
        assert(level.keys==1);
        current.close=true;
        current.IR_OnKeyboardPress(1);
        assert(level.keys==1 && !current.ForwardTarget());
        current.active=true;
        assert(!current.ForwardTarget());
        input.cbStack={&current};
        assert(!current.ForwardTarget());
        input.cbStack.clear();
        g_tutorial=nullptr;
    }
    puts("PASS 1000 nested intro releases, mouse forwarding, input capture, stale owners and reentrant button close");
}
enum State {eHidden,ePrepareDetector,eShowing,eIdle,eHiding};
struct MotionMark {std::string name;};
struct Projection {
    bool visible=true,detector=false;
    float fov=52;
    bool HudItemData(){return visible;}
    bool cast_custom_detector(){return detector;}
    float GetHudFov(){return fov;}
};
struct CCustomDevice : Projection {
    State state=eHidden, next=eHidden;
    int starts=0, turns=0;
    State GetState(){return state;}
    State GetNextState(){return next;}
    void SwitchState(State value){next=value;++starts;}
    void TurnDetectorInternal(bool on){assert(on);++turns;}
};
struct Inventory {
    int* active=nullptr;
    int slot=2,next=2;
    int* ActiveItem(){return active;}
    int GetActiveSlot(){return slot;}
    int GetNextActiveSlot(){return next;}
};
struct CActor {
    Inventory inv;
    CCustomDevice* device=nullptr;
    bool alive=true;
    CActor* cast_actor(){return this;}
    bool g_Alive(){return alive;}
    Inventory& inventory(){return inv;}
    CCustomDevice* GetDevice(bool){return device;}
} player,other;
CActor* Actor(){return &player;}
struct Object {CActor* owner=&player;CActor* H_Parent(){return owner;}} obj;
struct CHudItem : Projection {
    float DetectorReleaseTime=0.f;
    Object* m_object=&obj;
    int id=1;
    State current=ePrepareDetector,next=ePrepareDetector;
    State GetState(){return current;}
    State GetNextState(){return next;}
    void SwitchState(State s){next=s;}
    int& item(){return id;}
    void ShowPreparedDetector();
    void mark(State state, MotionMark mark);
    void end(State state);
};
"""
src += block(hud, "void CHudItem::ShowPreparedDetector()")
src += 'void CHudItem::mark(State state, MotionMark mark){\n'
src += block(hud, 'if (state == ePrepareDetector && mark.name == "Left")') + '}\n'
src += "void CHudItem::end(State state){switch(state){\n"
src += block(block(hud, "void CHudItem::OnAnimationEnd("), "case ePrepareDetector:") + "default:break;}}\n"
src += "float fov(CHudItem* pItem, CCustomDevice* pDevice){float psHUD_FOV_def=52,psHUD_FOV=52;\n"
src += camera[camera.index("if (pDevice && pDevice->cast_custom_detector()"):camera.index("else if (g_player_hud != nullptr && g_player_hud->GetBareHudFov()")]
src += r"""
    return psHUD_FOV;
}
void test_detector(){
    CHudItem right;
    CCustomDevice left;
    player.inv.active=&right.id;
    player.device=&left;
    right.mark(ePrepareDetector,{"Right"});
    right.mark(eIdle,{"Left"});
    assert(!left.starts);
    right.mark(ePrepareDetector,{"Left"});
    assert(left.starts==1 && left.turns==1 && left.next==eShowing);
    right.mark(ePrepareDetector,{"Left"});
    right.end(ePrepareDetector);
    assert(left.starts==1 && left.turns==1 && right.next==eIdle);
    left={};right.next=ePrepareDetector;
    right.end(ePrepareDetector);
    assert(left.starts==0); // completed release must not reopen a hidden detector
    right.DetectorReleaseTime=0.f;right.next=ePrepareDetector;
    right.end(ePrepareDetector);
    assert(left.starts==1 && left.turns==1);
    for(int i=0;i<10;++i){
        left={};right={};obj.owner=&player;player={};
        player.inv.active=&right.id;
        player.device=&left;
        switch(i){
        case 0:obj.owner=&other;break;
        case 1:right.m_object=nullptr;break;
        case 2:player.alive=false;break;
        case 3:player.inv.active=nullptr;break;
        case 4:player.inv.next=3;break;
        case 5:player.device=nullptr;break;
        case 6:right.next=eHiding;break;
        case 7:right.current=eIdle;break;
        case 8:left.next=eShowing;break;
        case 9:left.state=eHiding;break;
        }
        right.mark(ePrepareDetector,{"Left"});
        right.end(ePrepareDetector);
        assert(left.starts==0 && left.turns==0);
    }
    left.detector=true;
    for(float r:{40.f,52.f,73.f})for(float l:{32.f,52.f,78.f}){
        right.fov=r;left.fov=l;
        assert(fov(&right,&left)==r && fov(&right,nullptr)==r && fov(nullptr,&left)==52);
        left.visible=false;
        assert(fov(&right,&left)==r);
        left.visible=true;
        left.detector=false;
        assert(fov(&right,&left)==std::min(r,l));
        left.detector=true;
    }
    puts("PASS detector Left mark, no-mark fallback, duplicate events, ten cancellation paths and both hand projections");
}
int main(){test_intro();test_detector();}
"""
with tempfile.TemporaryDirectory() as folder:
    file = Path(folder) / "interaction.cpp"
    file.write_bytes(src.encode("latin1"))
    subprocess.run(["g++", "-std=c++17", "-no-pie", "-fsanitize=address,undefined", str(file), "-o", str(file.with_suffix(""))], check=True)
    subprocess.run([str(file.with_suffix(""))], check=True)
