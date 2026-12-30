"""Exercise engine menu state, sprint guards and casing impacts with isolated test doubles."""
from pathlib import Path
import subprocess, sys, tempfile

root = Path(sys.argv[1] if len(sys.argv) > 1 else '.') / 'src/xrGame'

def extract(file, start, end=None):
    src = (root / file).read_bytes().decode('latin1').replace('\r', '')
    i = src.index(start)
    return src[i:src.index(end, i + len(start)) if end else None] + '\n'

cpp = r'''
#include <algorithm>
#include <array>
#include <cassert>
#include <cmath>
#include <cstdint>
#include <iostream>
#include <map>
#include <string>
#include <vector>
using u32 = uint32_t;
using u16 = uint16_t;
using u8 = uint8_t;
#define MASTER_GOLD
#define VERIFY assert
#define R_ASSERT assert
#define R_ASSERT2(c, msg) assert(c)
#define VERIFY2(c, msg) assert(c)
enum {mmInventory, mmDeadBodySearch, mmTrade};
constexpr u16 NO_ACTIVE_SLOT=0, GRENADE_SLOT=4;
struct MenuWindow { int mode; int GetMenuMode(){return mode;} };
struct GameUI {
    MenuWindow* open=nullptr;
    MenuWindow* GetActiveInventoryWindow(){return open;}
} ui;
GameUI* current=&ui;
GameUI* CurrentGameUI(){return current;}
struct CObject {};
struct GameLevel {
    CObject* CurrentViewEntity(){return nullptr;}
    bool IsDemoPlayStarted(){return false;}
} level;
GameLevel& Level(){return level;}
bool single=true;
bool IsGameTypeSingle(){return single;}
struct CHUDState {enum {eHidden,eShowing,eIdle,eSprintStart,eSprintEnd,eHiding};};
struct CHudItem: CHUDState {
    int state=eIdle,next=eIdle,stops=0;
    int GetState() const{return state;}
    int GetNextState() const{return next;}
    bool IsShowing(){return state==eShowing;}
    bool IsHidden(){return state==eHidden;}
    void StopCurrentAnimWithoutCallback(){++stops;}
    void SwitchState(int s){state=next=s;}
    bool SendDeactivateItem(bool);
    int sent=0;
    void SendHiddenItem(){++sent;next=eHiding;}
};
struct Item: CHudItem {
    u16 base=16;
    bool allowed=true,hasHud=true;
    int discards=0;
    CHudItem* cast_hud_item(){return hasHud?this:nullptr;}
    u16 BaseSlot(){return base;}
    bool IsSprintAllowed(){return allowed;}
    void DiscardState(){++discards;}
    void ActivateItem(){SwitchState(eShowing);}
};
using PIItem=Item*;
using CCustomOutfit=Item;
struct PlayerHud{bool allow_activation(CHudItem*){return true;}} hud,*g_player_hud=&hud;
struct SlotData{
    PIItem m_pIItem=nullptr;
    bool enabled=true;
    bool CanBeActivated(){return enabled;}
};
struct CInventory;
struct CActor:CObject {
    bool player=true,animating=false;
    CInventory* inv=nullptr;
    CCustomOutfit* suit=nullptr;
    CCustomOutfit* GetOutfit(){return suit;}
    CInventory& inventory(){return *inv;}
    CActor* cast_actor(){return player?this:nullptr;}
    CActor* cast_game_object(){return this;}
    CObject* dcast_CObject(){return this;}
    CActor* HudAnimator(){return this;}
    bool IsAnyAnimatorActive(){return animating;}
    bool InventoryAllowSprint();
};
struct CInventory {
    CActor* m_pOwner=nullptr;
    bool MenuBlocksHands=false, HideHandsInMenu=true, server=true;
    std::array<u8,17> m_blocked_slots{};
    std::array<SlotData,17> m_slots{};
    u16 m_iActiveSlot=0,m_iNextActiveSlot=0,prev=0;
    PIItem m_pNewGrenade=nullptr;
    bool OnServer(){return server;}
    u16 FirstSlot() const{return 1;}
    u16 LastSlot() const{return 16;}
    u16 GetActiveSlot(){return m_iActiveSlot;}
    u16 GetNextActiveSlot(){return m_iNextActiveSlot;}
    u16 GetPrevActiveSlot(){return prev;}
    void SetPrevActiveSlot(u16 i){prev=i;}
    PIItem ActiveItem(){return ItemFromSlot(m_iActiveSlot);}
    PIItem ItemFromSlot(u16) const;
    void UpdateMenuHands();
    void Update();
    void UpdateDropTasks(){}
    void TryDeactivateActiveSlot(bool);
    void TryActivatePrevSlot();
    bool IsSlotBlocked(PIItem const) const;
    bool IsSlotBlocked(u16) const;
    void Activate(u16,bool=false,bool=false);
    void SetSlotsBlocked(u16,bool);
    void BlockSlot(u16);
    void UnblockSlot(u16);
    void Ruck(PIItem){assert(false);}
    void Slot(u16,PIItem){assert(false);}
    void EnsureSlotItemFromRuck(u16){assert(false);}
};
'''
cpp += extract('HudItem.cpp','bool CHudItem::SendDeactivateItem(', 'void CHudItem::SendHiddenItem(')
cpp += extract('Actor_Network.cpp', 'bool CActor::InventoryAllowSprint()', 'bool CActor::BonePassBullet')
cpp += extract('Inventory.cpp','void CInventory::Activate(u16', 'void CInventory::PutGrenade')
cpp += extract('Inventory.cpp','PIItem CInventory::ItemFromSlot(u16', 'void CInventory::SendActionEvent')
cpp += extract('Inventory.cpp','void CInventory::UpdateMenuHands()', 'void CInventory::UpdateDropTasks()')
cpp += extract('Inventory.cpp','void CInventory::SetSlotsBlocked(u16')
cpp += r'''
struct Fvector {
    float x=0,y=0,z=0;
    float dotproduct(const Fvector& b){return x*b.x+y*b.y+z*b.z;}
};
struct {u32 dwTimeGlobal=0;} Device;
std::vector<int> events;
std::vector<float> gains;
struct Sound {
    int id;
    void play_no_feedback(void*,int,int,Fvector* p,float* volume){
        assert(p && p->x==7.f);
        events.push_back(id);
        gains.push_back(*volume);
    }
};
struct Pair {std::vector<Sound> CollideSounds;};
struct Materials {
    std::vector<std::string> names{"default","objects\\small_metal_trash","concrete","brass"};
    std::map<std::pair<u16,u16>,Pair> sounds;
    auto GetMaterialIt(std::string n){return std::find(names.begin(),names.end(),n);}
    auto FirstMaterial(){return names.begin();}
    auto LastMaterial(){return names.end();}
    Pair* GetMaterialPair(u16 s,u16 c){
        auto i=sounds.find({s,c});
        return i==sounds.end()?nullptr:&i->second;
    }
} GMLib;
#define GET_RANDOM(v) (v).at(0)
struct CShell;
struct dxGeomUserData {CShell* ph_ref_object;};
dxGeomUserData* retrieveGeomUserData(dxGeomUserData* g){return g;}
template<class T>T smart_cast(CShell* c){return c;}
struct dContact {
    struct {dxGeomUserData* g1=nullptr,*g2=nullptr;} geom;
    struct {float bounce=0,bounce_vel=0;int mode=1;} surface;
};
constexpr int dContactBounce=4;
struct SGameMtl {};
struct CShell {
    u32 LastImpactTime=0;
    u8 AudibleImpacts=0;
    bool alive=true,hasPhysics=true,HudEjection=true;
    Fvector velocity{0,-3,0};
    bool getDestroy(){return !alive;}
    bool PPhysicsShell(){return hasPhysics;}
    void PHGetLinearVell(Fvector& v){v=velocity;}
    void PlaySurfaceImpact(u16,u16,Fvector,const Fvector&);
    static void ContactCallback(bool&,bool,dContact&,SGameMtl*,SGameMtl*);
};
'''
cpp += extract('Shell.cpp','void CShell::ContactCallback(', 'void CShell::Eject()')
cpp += r'''
int main(){
    MenuWindow inventory{mmInventory},body{mmDeadBodySearch},trade{mmTrade};
    for(u16 slot : {1,2,3,16}){
        for(int state : {CHUDState::eIdle,CHUDState::eShowing,CHUDState::eHidden}){
            CActor a;
            CInventory v;
            v.m_pOwner=&a;
            a.inv=&v;
            Item gun,suit;
            gun.base=slot;
            v.m_slots[slot].m_pIItem=&gun;
            v.m_iActiveSlot=v.m_iNextActiveSlot=slot;
            gun.SwitchState(state);
            ui.open=&inventory;
            v.Update();
            if(state==CHUDState::eIdle){
                assert(gun.next==CHUDState::eHiding && !v.m_iNextActiveSlot);
                assert(v.ActiveItem()==&gun);
                gun.SwitchState(CHUDState::eHidden);
                v.Update();
            }
            assert(v.MenuBlocksHands && !v.ActiveItem() && v.prev==slot);
            assert(v.IsSlotBlocked(u16(16)) && !v.IsSlotBlocked(u16(17)));
            v.Activate(slot);
            assert(!v.m_iNextActiveSlot && v.prev==slot);
            ui.open=&body;
            for(int i=0;i<120;++i)v.Update();
            assert(gun.discards==1);
            ui.open=&trade;
            a.animating=true;
            for (int i=0; i<8; ++i) v.Update();
            assert(!v.ActiveItem() && v.MenuBlocksHands && v.prev==slot);
            a.animating=false;
            v.Update();
            assert(v.ActiveItem()==&gun && !v.prev && !v.MenuBlocksHands);
            ui.open=&body;
            v.Update();
            assert(!v.ActiveItem() && v.prev==slot);
            current=nullptr;
            v.Update();
            assert(v.ActiveItem()==&gun);
            current=&ui;
            if(slot==2){
                v.Update();
                v.SetSlotsBlocked(1<<slot,true);
                ui.open=nullptr;
                v.Update();
                assert(!v.ActiveItem() && v.prev==slot);
                v.SetSlotsBlocked(1<<slot,false);
                v.Update();
                assert(v.ActiveItem()==&gun && !v.prev);
            }
            ui.open=&inventory;
            a.player=false;v.Update();assert(v.ActiveItem()==&gun);
            a.player=true;single=false;v.Update();assert(v.ActiveItem()==&gun);
            single=true;v.HideHandsInMenu=false;v.Update();assert(v.ActiveItem()==&gun);
            v.HideHandsInMenu=true;v.server=false;v.Update();assert(v.ActiveItem()==&gun);
            v.server=true;
            gun.SwitchState(CHUDState::eIdle);
            assert(a.InventoryAllowSprint());
            gun.next=CHUDState::eSprintEnd;assert(!a.InventoryAllowSprint());
            gun.state=CHUDState::eSprintEnd;gun.next=CHUDState::eIdle;
            assert(!a.InventoryAllowSprint());
            gun.state=CHUDState::eIdle;assert(a.InventoryAllowSprint());
            gun.allowed=false;assert(!a.InventoryAllowSprint());
            gun.allowed=true;suit.allowed=false;a.suit=&suit;assert(!a.InventoryAllowSprint());
            a.suit=nullptr;
            v.Update();
            assert(gun.next==CHUDState::eHiding);
            gun.SwitchState(CHUDState::eHidden);
            v.Update();
            v.m_slots[slot].m_pIItem=nullptr;
            ui.open=nullptr;
            v.Update();
            assert(!v.ActiveItem() && a.InventoryAllowSprint());
        }
    }
    // An already queued hide is successful without emitting another event.
    {
        Item gun;
        gun.SwitchState(CHUDState::eIdle);
        assert(gun.SendDeactivateItem(true) && gun.next==CHUDState::eHiding);
        assert(gun.SendDeactivateItem(true) && gun.sent==1);
    }
    // Closing the menu before the hide animation ends must not lose the slot.
    {
        CActor a;
        CInventory v;
        v.m_pOwner=&a;
        a.inv=&v;
        Item gun;
        v.m_slots[16].m_pIItem=&gun;
        v.m_iActiveSlot=v.m_iNextActiveSlot=16;
        ui.open=&inventory;
        v.Update();
        assert(gun.next==CHUDState::eHiding);
        ui.open=nullptr;
        v.Update();
        gun.SwitchState(CHUDState::eHidden);
        v.Update();
        assert(v.ActiveItem()==&gun && gun.IsShowing());
    }
    CShell casing;
    dxGeomUserData data{&casing};
    dContact contact;
    contact.geom.g2=&data;
    bool collide=false;
    CShell::ContactCallback(collide,false,contact,nullptr,nullptr);
    assert(casing.HudEjection);
    collide=true;
    CShell::ContactCallback(collide,false,contact,nullptr,nullptr);
    assert(!casing.HudEjection && contact.surface.bounce==.35f);
    assert(contact.surface.bounce_vel==.55f && contact.surface.mode==5);
    auto impact=[&](u32 now,float speed){
        casing.velocity={12.f,speed,0};
        Device.dwTimeGlobal=now;
        casing.PlaySurfaceImpact(2,3,{7,0,0},{0,1,0});
    };
    impact(0,3);assert(events.empty());
    GMLib.sounds[{2,3}].CollideSounds={{1}};
    GMLib.sounds[{2,1}].CollideSounds={{2}};
    GMLib.sounds[{0,3}].CollideSounds={{3}};
    casing.alive=false;impact(0,-3);casing.alive=true;
    casing.hasPhysics=false;impact(0,-3);casing.hasPhysics=true;
    impact(0,.39f);assert(events.empty());
    impact(UINT32_MAX-40,-.4f);assert(events.size()==1 && gains[0]==.22f);
    impact(43,3);assert(events.size()==1);
    impact(44,.84f);assert(events.size()==1);
    GMLib.sounds[{2,3}].CollideSounds.clear();
    impact(44,.85f);assert(events.size()==2 && gains[1]<gains[0]);
    GMLib.sounds.erase({2,1});
    impact(129,20);assert(gains[2]==.95f*.55f);
    impact(214,-4);
    assert((events==std::vector<int>{1,2,3}));
    casing=CShell{};
    GMLib.names.clear();impact(300,-3);assert(events.size()==3);
    std::cout<<"PASS menu lock, timed use and restore, repeated hide event, queued sprint exit, shell bounce, impact materials and cooldown\n";
}
'''
with tempfile.TemporaryDirectory() as tmp:
    path = Path(tmp) / 'actions.cpp'
    path.write_bytes(cpp.encode('latin1'))
    exe = path.with_suffix('')
    subprocess.run(['g++','-std=c++23','-O1','-g','-fsanitize=address,undefined','-fno-omit-frame-pointer','-no-pie',str(path),'-o',str(exe)],check=True)
    subprocess.run([str(exe)],check=True)
