"""Run selected production functions in isolation with small test doubles."""
from pathlib import Path
import subprocess,tempfile,sys
root=Path(sys.argv[1] if len(sys.argv)>1 else '.')/'src/xrGame'
def extract(filename,begin,end):
    t=(root/filename).read_bytes().decode('latin1').replace('\r','')
    i=t.index(begin)
    return t[i:t.index(end,i+len(begin))]
code=r'''
#include <cassert>
#include <algorithm>
#include <cstdint>
#include <vector>
#include <string>
#include <map>
#include <mutex>
#include <iostream>
using u8=uint8_t; using s32=int; using u16=uint16_t; using u32=uint32_t;
namespace ALife {using _OBJECT_ID=u16; constexpr u16 INVALID_OBJECT_ID=65535;}
using xr_string=std::string;
template<class T>using xr_vector=std::vector<T>;
using xrCriticalSection=std::mutex;
using xrCriticalSectionGuard=std::lock_guard<xrCriticalSection>;
struct CSE_ALifeTraderAbstract {int m_rank;std::string m_character_name;};
std::map<u16,CSE_ALifeTraderAbstract> traders;
'''
code+=extract('ui/UIStalkersRankingWnd.cpp','namespace StalkersRanking','static CSE_ALifeTraderAbstract* FindTrader')
code+='''
static CSE_ALifeTraderAbstract* FindTrader(u16 id) {
    return traders.count(id) ? &traders.at(id) : nullptr;
}
'''
code+=extract('ui/UIStalkersRankingWnd.cpp','class Registry','} // namespace StalkersRanking')+'}\n'
code+=r'''
constexpr u8 eFire=2,eFire2=3;
struct motion_marks {std::string name;};
struct Fvector {void set(int){} operator int() const{return 0;}};
struct Parent {Parent* cast_entity(){return this;} void g_fireParams(void*,Fvector&,Fvector&){}};
struct Base {void OnMotionMark(u8,const motion_marks&){}};
struct CWeaponKnife:Base{
    using inherited=Base;
    int hits=0;
    bool ChainMarked=false,ChainWindow=false,StrikeDelivered=false,oldStrikeMethod=false;
    int m_eHitType{},m_eHitType_1{},fCurrentHit{},fvHitPower_1[1]{},g_SingleGameDifficulty{},fHitImpulse_cur{},fHitImpulse_1{};
    int m_hit_dist{},m_Hit1Distance{},m_Hit2Distance{},m_splash_dir{},m_Hit1SplashDir{},m_Hit2SplashDir{},m_splash_radius{},m_Hit1SplashRadius{},m_Hit2SplashRadius{},m_Splash1HitsCount{},m_Splash2HitsCount{},m_hits_count{},m_perv_hits_count{},m_Splash1PerVictimsHCount{},fireDistance{};
    int get_LastFP(){return 0;} int get_LastFD(){return 0;}
    Parent parent;Parent* H_Parent(){return &parent;}
    void KnifeStrike(int,int){hits++;}
    void OnMotionMark(u8,const motion_marks&);
    void OnKnifeStrike(u8);
    void FastKick();
    void begin(){
'''
code+=extract('WeaponKnife.cpp','void CWeaponKnife::switch2_Attacking(u8 state)','CActor* pActor').split('{',1)[1]
code+='}\n};\n'
code+=extract('WeaponKnife.cpp','void CWeaponKnife::OnMotionMark','void CWeaponKnife::OnAnimationEnd')
code+=extract('WeaponKnife.cpp','void CWeaponKnife::FastKick()','void CWeaponKnife::setHitImpulse')
code+=r'''
struct CMissile {
    int count=0;
    void set_destroy_time(u32){}
    CMissile* cast_missile(){return this;}
    void Throw(){count++;}
};
struct CBolt: CMissile {
    using inherited=CMissile;
    bool m_throw=false,attached=true,m_constpower=false;
    u32 m_dwDestroyTimeMax=10,phTimefactor=1;
    CMissile* m_fake_missile=this;
    bool H_Parent(){return attached;}
    void spawn_fake_missile(){}
    void setup_throw_params(bool){}
    void Throw();
    void FastThrow();
};
'''
code+=extract('Bolt.cpp','void CBolt::Throw()', 'bool CBolt::Useful')
code+=extract('Bolt.cpp','void CBolt::FastThrow()', '\n}')+'\n}\n'
code+=r'''
constexpr u16 NO_ACTIVE_SLOT=0,INV_SLOT_2=2,INV_SLOT_3=3,HELMET_SLOT=12,PISTOL_SLOT_NEW=16;
bool enabled=true;
bool InventoryHolsterPistolSlotActiveInSettings(){return enabled;}
struct Item{
    u16 base;bool knife=false,binoc=false;
    Item* cast_weapon(){return this;}
    Item* cast_weapon_knife(){return knife?this:nullptr;}
    Item* cast_weapon_binoculars(){return binoc?this:nullptr;}
    u16 BaseSlot(){return base;}
};
using CInventoryItem=Item;using PIItem=Item*;
struct CCustomOutfit{bool bIsHelmetAvaliable=true;};
struct Owner{
    bool player=true;bool cast_actor(){return player;}
    bool CanPutInSlot(PIItem,u16){return true;}
    CCustomOutfit* GetOutfit(){return nullptr;}
};
struct CInventory{
    bool m_bSlotsUseful=true;
    Owner* m_pOwner;
    Owner* GetOwner() const{return m_pOwner;}
    PIItem ItemFromSlot(u16) const{return nullptr;}
    bool CanPutInSlot(PIItem,u16,bool=false) const;
};
'''
code+=extract('InventoryWeaponSlotLayout.cpp','bool InventoryHolsterExclusivePistolFootprint','u16 InventoryResolveSidearmEquipSlot')
code+=extract('Inventory.cpp','bool CInventory::CanPutInSlot(PIItem','\n}')+'\n}\n'
code+=r'''
int main(){
    using namespace StalkersRanking;
    Registry r;
    traders[1]={111,"one"};traders[2]={111,"two"};traders[0]={5,"player"};
    for(u16 id : {1,2,1,0,3,65535})r.Add(id);
    auto s=r.Snapshot();
    assert(s.size()==3 && s[0].Id==1 && s[1].Id==2 && ActorPlace(s,0)==2);
    traders.erase(1);r.Remove(2);traders[3]={999,"recycled"};
    auto t=r.Snapshot();
    assert(t.size()==1 && t[0].Id==0 && s[0].Name=="one");
    r.Add(3);assert(r.Snapshot()[0].Name=="recycled");
    CWeaponKnife k;
    for(int i=0;i<100;i++){
        k.begin(); k.oldStrikeMethod=i%2;u8 mode=i%3?eFire:eFire2;
        k.OnMotionMark(mode,{"mm_unpend"});k.OnMotionMark(5,{"Left"});
        assert(k.hits==i);
        k.OnMotionMark(mode,{"Left"});k.OnMotionMark(mode,{"Right"});k.OnKnifeStrike(mode);
        assert(k.hits==i+1);
    }
    k.FastKick();k.FastKick();assert(k.hits==102);
    CBolt b;
    for(int i=0;i<100;i++){b.m_throw=false;b.Throw();b.Throw();assert(b.count==i+1);}
    b.FastThrow();b.FastThrow();assert(b.count==102);
    b.attached=false;b.FastThrow();b.attached=true;b.m_fake_missile=nullptr;b.FastThrow();
    assert(b.count==102);
    Owner owner;CInventory inv{true,&owner};Item pistol{2},rifle{3};
    for (int slot : {2,3}){
        assert(!inv.CanPutInSlot(&pistol,slot,true) && inv.CanPutInSlot(&rifle,slot));
        owner.player=false;assert(inv.CanPutInSlot(&pistol,slot));owner.player=true;
        enabled=false;assert(inv.CanPutInSlot(&pistol,slot));enabled=true;
    }
    assert(inv.CanPutInSlot(&pistol,16));
    std::cout<<"PASS isolated C++ ranking, stale IDs, 102 knife attacks, 102 throws, player/NPC slots\n";
}
'''
with tempfile.TemporaryDirectory() as tmp:
    f=Path(tmp)/'checks.cpp'
    f.write_text(code,encoding='latin1')
    exe=f.with_suffix('')
    subprocess.run(['g++','-std=c++23','-g','-O1','-fno-omit-frame-pointer','-fsanitize=address,undefined','-no-pie',str(f),'-o',str(exe)],check=True)
    subprocess.run([str(exe)],check=True)
