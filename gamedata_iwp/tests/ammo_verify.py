"""Compile and exercise the real chamber helpers and both NPC reload guards, in isolation."""
from pathlib import Path
import tempfile, subprocess, sys, os
root=Path(sys.argv[1] if len(sys.argv)>1 else '.')/'src/xrGame'
def source(f):return (root/f).read_bytes().decode("latin1").replace('\r','')
def block(s,start,end):
 i=s.index(start)
 return s[i:s.index(end,i+len(start))]
w=source("Weapon.cpp")
gl=source("WeaponMagazinedWGrenade.cpp")
wm=source("WeaponMagazined.cpp")
legacy=source("Legacy/object_actions.cpp")
rbmk=source("RbmkObjectHandlerPlanner.cpp")
spawn=block(w,'iAmmoChamberElapsed = E->a_chamber_elapsed;','UpdateAltScope();')
code=r'''
#include <cassert>
#include <algorithm>
#include <cstdint>
#include <string>
#include <vector>
#include <iostream>
using u8=uint8_t; using u16=uint16_t; using u32=uint32_t;
using std::swap;
using xr_vector=std::vector<std::string>; 
using string128=std::string;
bool process_if_exists(const char*,const char*,int&,bool){return false;}
bool process_if_exists_set(const char*,const char*,const char*& str,bool){str="ammo_7.62x25";return true;}
int _GetItemCount(const char*){return 1;}
void _GetItem(const char* str,int i,string128& s){assert(!i);s=str;}
struct shared_str{void printf(const char*,int){} const char* operator*(){return "";}};
struct Settings {bool line_exist(const char*,const char*){return false;}u32 r_u32(const char*,const char*){return 0;}} settings,*pSettings=&settings;
struct CCartridge {
    std::string name; u8 m_LocalAmmoType=0; struct {float kDisp=1;} param_s;
    void Load(const char* name_,u8 type){name=name_;m_LocalAmmoType=type;}
};
struct CWeapon {
    int iAmmoChamberElapsed=0,iChamberSize=1,iMagazineSize=30,iMagazineSize2=30,m_BriefInfo_CalcFrame=0;
    bool m_bAmmoInChamber=true,m_bGrenadeMode=false,actor=false,jam=false;
    int spare=90;
    struct {int MagazineElapsed=0,GrenadeElapsed=0;} AmmoElapsed;
    struct {u8 MagazineType=0,GrenadeType=0;} AmmoType;
    int fire_mode=0; enum {eGlauncherFire=0,eSilencerFire=1,eDefaultFire=2};
    std::vector<CCartridge> m_chamber, m_magazine,m_magazine2;
    CCartridge m_DefaultCartridgeInChamber,m_DefaultCartridge,m_DefaultCartridge2;
    std::vector<std::pair<u8,int>> m_mags_capacity;
    xr_vector m_ammoTypes={"fmj","ap"},m_ammoTypes2={"vog"};
    u8 m_ChamberAmmoType=0;
    float m_fCurrentCartirdgeDisp=0;
    int GetAmmoElapsed() const {return AmmoElapsed.MagazineElapsed;}
    int GetAmmoChamberElapsed() const {return iAmmoChamberElapsed;}
    bool IsGrenadeMode() const {return m_bGrenadeMode;}
    bool IsSilencerAttached() const {return false;}
    bool ParentIsActor() const {return actor;}
    bool IsMisfire() const {return jam;}
    int GetAmmoMagSize() const {return iMagazineSize;}
    int GetTargetAmmoType() const {return AmmoType.MagazineType;}
    int GetSuitableAmmoTotal() const {return GetActiveAmmoCount()+spare;}
    const xr_vector& getAmmoTypes(bool for_grenade_mode=false) const;
    void PerformSwitchGL();
    void SetChamberAmmoElapsed(int ammo_count);
    void GiveAmmoFromMagToChamber();
    void FeedRifleChamber();
    void DeleteAmmoInChamber();
    int GetMagCapacity();
    bool install_upgrade_ammo_class(const char*,bool);
    bool installGL(const char*,bool);
    void fill(int n,u8 kind) {
        assert(!m_bGrenadeMode);
        AmmoType.MagazineType=kind;
        AmmoElapsed.MagazineElapsed=n;
        m_DefaultCartridge.Load(m_ammoTypes.at(kind).c_str(),kind);
        m_magazine.assign(n,m_DefaultCartridge);
    }
    void restore(unsigned count,u8 type) {
        struct Saved{int a_chamber_elapsed;u8 chamber_ammo_type;} saved{int(count),type};
        auto E=&saved;
''' + spawn.replace('*m_ammoTypes[m_ChamberAmmoType]','m_ammoTypes.at(m_ChamberAmmoType).c_str()') + '''
    }
    void finishSpawnGL(){
''' + block(gl,'iMagazineSize = m_bGrenadeMode ? 1 : iMagazineSize2;','\n\t}').replace('CShootingObject::fire_mode','fire_mode') + '''
    }
''' + block(source("Weapon.h"),"int GetActiveAmmoCount() const","\n\tIC int") + '''
    bool canReload(){
''' + block(wm,'const int Loaded = ParentIsActor()', 'if (!SetKeyRepeatFlag')+'''
        return true;} return false;
    }
};
#define VERIFY assert
void legacy(CWeapon* weapon,bool& reload){
''' + block(legacy,'const int Loaded = weapon->GetActiveAmmoCount();','object().inventory().Action') + '''
    reload=true;
}
void rbmk(CWeapon* weapon,bool& reload){
''' + block(rbmk,'if (!weapon->IsMisfire() && (weapon->GetActiveAmmoCount()) > 0)','StalkerOwner->inventory().Action') + '''
    reload=true;
}
'''
code+=block(source('WeaponUpgrade.cpp'),'bool CWeapon::install_upgrade_ammo_class','bool CWeapon::install_upgrade_disp')
code+=block(gl,'bool CWeaponMagazinedWGrenade::install_upgrade_ammo_class','bool CWeaponMagazinedWGrenade::install_upgrade_impl').replace('xr_vector<shared_str>','xr_vector').replace('CWeaponMagazinedWGrenade::install_upgrade_ammo_class','CWeapon::installGL')
code+=block(w,'void CWeapon::SetChamberAmmoElapsed','u32\tCWeapon::ef_main_weapon_type')
code+=block(w,'void CWeapon::GiveAmmoFromMagToChamber()', 'void CWeapon::UnloadChamber(')
code+=block(w,'int CWeapon::GetMagCapacity()','\n}')+'\n}\n'
code+=block(gl,'void CWeaponMagazinedWGrenade::PerformSwitchGL()', 'bool CWeaponMagazinedWGrenade::Action(').replace('CWeaponMagazinedWGrenade::','CWeapon::').replace('CShootingObject::fire_mode','fire_mode')
code+=block(gl,'const xr_vector<shared_str>& CWeaponMagazinedWGrenade::getAmmoTypes','int CWeaponMagazinedWGrenade::GetCurrentElapsed').replace('xr_vector<shared_str>','xr_vector').replace('CWeaponMagazinedWGrenade::','CWeapon::')
code+=r'''
void npc(CWeapon &w,bool want){
    bool a=false,b=false;
    legacy(&w,a);rbmk(&w,b);
    assert(a==want && b==want);
    w.actor=false;
    if(w.spare || w.IsMisfire())assert(w.canReload()==want);
}
int main(){
 for(int capacity: {2,8,17,30,45,60,100}){
    CWeapon w; w.iMagazineSize=w.iMagazineSize2=capacity;
    w.fill(capacity,1);
    w.restore(0,0);
    assert(w.GetActiveAmmoCount()==capacity && w.GetAmmoElapsed()==capacity-1);
    assert(w.m_chamber.size()==1 && w.m_chamber.back().name=="ap");
    npc(w,false);
    w.actor=true;assert(w.canReload());
    w.fill(capacity,0);w.GiveAmmoFromMagToChamber();
    assert(w.GetActiveAmmoCount()==capacity+1 && w.m_chamber.back().name=="ap");
    assert(!w.canReload());npc(w,false);
    w.jam=true; npc(w,true);w.jam=false;
    w.PerformSwitchGL();
    assert(w.GetActiveAmmoCount()==0);npc(w,true);
    w.SetChamberAmmoElapsed(999);assert(w.m_chamber.size()==1 && w.m_chamber.back().name=="ap");
    w.m_ChamberAmmoType=0; w.SetChamberAmmoElapsed(1);
    assert(w.m_chamber.size()==1 && w.m_chamber.back().name=="fmj");
    w.PerformSwitchGL();
    assert(w.GetActiveAmmoCount()==capacity+1);
    for(int i=capacity;i>=0;--i){
        w.DeleteAmmoInChamber();w.GiveAmmoFromMagToChamber();
        assert(w.GetActiveAmmoCount()==i && w.GetAmmoChamberElapsed()==(i?1:0));
        npc(w,i<capacity);
    }
    w.fill(capacity-1,1);w.GiveAmmoFromMagToChamber();w.spare=0;npc(w,false);
    w.m_ChamberAmmoType=255;w.SetChamberAmmoElapsed(78);
    assert(w.m_ChamberAmmoType==0 && w.m_chamber.size()==1);
    w.SetChamberAmmoElapsed(-3); assert(w.m_chamber.empty());
    w.m_ammoTypes.clear(); w.SetChamberAmmoElapsed(1); assert(w.m_chamber.empty());
 }
 for(int mode=0;mode<3;++mode){
    CWeapon upgraded;
    upgraded.m_ChamberAmmoType=upgraded.AmmoType.MagazineType=1;
    if(mode==2)upgraded.PerformSwitchGL();
    auto apply=mode?&CWeapon::installGL:&CWeapon::install_upgrade_ammo_class;
    assert((upgraded.*apply)("up_sect_fifthc_mp5",true));
    assert(upgraded.m_ChamberAmmoType==1 && upgraded.getAmmoTypes().size()==2);
    assert((upgraded.*apply)("up_sect_fifthc_mp5",false));
    if(mode==2)upgraded.PerformSwitchGL();
    assert(upgraded.getAmmoTypes().size()==1 && upgraded.m_ChamberAmmoType==0);
    assert(upgraded.getAmmoTypes().at(upgraded.m_ChamberAmmoType)=="ammo_7.62x25");
 }
 CWeapon old;old.fill(30,1);old.m_bGrenadeMode=true;old.restore(0,0);
 assert(old.m_chamber.size()==1 && old.m_chamber.back().name=="ap" && old.GetAmmoElapsed()==29);
 old.finishSpawnGL();
 assert(old.GetActiveAmmoCount()==0);old.PerformSwitchGL();
 assert(old.GetActiveAmmoCount()==30 && old.GetAmmoChamberElapsed()==1);
 CWeapon gl;
 gl.fill(30,0);gl.m_bGrenadeMode=true;gl.restore(1,1);
 assert(gl.m_chamber.size()==1 && gl.m_chamber.back().name=="ap");
 std::cout<<"PASS 7 capacities, two NPC planners, tactical reload, jam, mixed ammo, GL, caliber upgrades, old saves, packet clamping\n";
}
'''
with tempfile.TemporaryDirectory() as d:
 p=Path(d)/'ammo.cpp';p.write_text(code,encoding="latin1")
 subprocess.run([os.environ.get('CXX','g++'),'-std=c++17','-D_GLIBCXX_ASSERTIONS','-g','-fsanitize=address,undefined','-no-pie',str(p),'-o',str(p.with_suffix(''))],check=True)
 env=os.environ.copy()
 env.setdefault('ASAN_OPTIONS','detect_leaks=0')
 subprocess.run([str(p.with_suffix(''))],check=True,env=env)
