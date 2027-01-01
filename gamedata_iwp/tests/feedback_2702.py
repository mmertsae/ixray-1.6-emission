"""Validate actual weapon gates, booster countdown and the installed UI data."""
from pathlib import Path
from collections import Counter
import itertools
import math
import re
import struct
import subprocess
import sys
import tempfile
import xml.etree.ElementTree as ET

root = Path(__file__).resolve().parents[2]
game = Path(sys.argv[1]) if len(sys.argv)>1 else root / 'gamedata'
ui = game / 'configs/ui'
source = root / 'src/xrGame'

def doc(name):
    return ET.fromstring((ui / (name+'.xml')).read_text('cp1251'))

def rect(el):
    x, y, w, h = (float(el.attrib[k]) for k in ('x','y','width','height'))
    return x, y, x+w, y+h

def layout(elements, w=1024, h=768):
    boxes = [(el.tag, rect(el)) for el in elements]
    for key, (l,t,r,b) in boxes:
        assert 0 <= l < r <= w and 0 <= t < b <= h, key
    for (a, (l,t,r,b)), (c, (x,y,u,v)) in itertools.combinations(boxes,2):
        assert min(r,u) <= max(x,l) or min(b,v) <= max(t,y), (a,c)

def read(name):
    return (source/name).read_text('latin1')

def extract(text, begin, end):
    i = text.index(begin)
    return text[i:text.index(end, i+len(begin))]

def string_ids(text):
    return set(re.findall(r'"(ui_(?:gunsl_)?inGame2_circle_\w+)"',text))

wnd = read('ui/UIMainIngameWnd.cpp')
names = string_ids(wnd)
atlas = doc('textures_descr/ui_actor_hint_wnd_9')
defs = {el.get('id'):el for el in atlas.findall('./file/texture')}
assert names <= defs.keys(), names-defs.keys()
all_ids = Counter(k for p in (ui/'textures_descr').glob('*.xml')
                  for k in re.findall(r'id="([^"]+)"',p.read_text('latin1')))
for name in names:
    assert all_ids[name] == 1, name
    l,t,r,b = rect(defs[name])
    assert r<=1024 and b<=1024 and 30<=r-l<=37 and 30<=b-t<=35, name

for suffix,aspect in [('',1),('_16',.75)]:
    main=doc('maingame'+suffix)
    widgets = [el for el in main if el.tag.startswith('indicator_')]
    assert len(widgets)==len(set(el.tag for el in widgets))==21
    layout(widgets+[main.find('icons_scroll_view')])
    for widget in widgets:
        l,t,r,b = rect(widget)
        if widget.tag.startswith('indicator_booster'):
            text=widget.find('text')
            assert text.get('align')=='c' and float(text.get('y'))<=-16
            assert widget.findtext('texture') in defs
            assert t-17>=655 and b<768
        else:
            assert math.isclose(r-l,aspect*(b-t)),widget.tag
    panel=doc('actor_menu_item'+suffix).find('wpn_params')
    keys=['cap_ammo_count','cap_ammo_count2','cap_speed','val_speed','cap_ammo_types','cap_ammo_used_type']
    keys += ['static_ammo_type'+str(n) for n in (1,2,3)]
    layout([panel.find(k) for k in keys],float(panel.get('width')),float(panel.get('height')))
    assert [rect(panel.find(k))[1] for k in keys[::2]] == [84,100,116,132,132]
    assert panel.findtext('cap_speed/text')=='ui_bullet_speed'
    logo = [el for el in doc('ui_mm_main'+suffix).findall('.//auto_static')
            if el.findtext('texture') == r'ui\iwp_emission']
    assert len(logo)==1 and rect(logo[0])[:2]==(5,5)
    assert float(logo[0].get('width'))==2*float(logo[0].get('height'))*aspect
for asset,w,h in [('iwp_pointer',128,128),('iwp_emission',1024,512)]:
    data=(game/'textures/ui'/(asset+'.dds')).read_bytes()
    assert data[:4]==b'DDS ' and struct.unpack_from('<II',data,12)==(h,w)
    assert len(data)==128+w*h*(4 if w==128 else 1)
for name in ('cursor','backend/cursor'):
    assert doc(name).findtext('cursor/texture') == r'ui\iwp_pointer'
print('PASS HUD and menu resources, 21 indicators, two aspect ratios and weapon card bounds')

weapon=read('Weapon.cpp')
busy=extract(weapon,'const auto Busy = [](u8 Value)','// Reload events are queued.')
alt=extract(weapon,'case kWPN_ZOOM_ALTER:', 'case kQUICK_KICK:')
hud=read('HudItem.cpp')
fallback=extract(hud,'if (m_startedMotionState == ePrepareDetector && DetectorReleaseTime >','for (auto& M : marks)')
mag=read('WeaponMagazined.cpp')
ordinary=extract(mag,'void CWeaponMagazined::state_Fire(', 'void CWeaponMagazined::state_FireChamber(')
assert ordinary.rindex('++m_iShotNum') < ordinary.rindex('OnShot();')
boost=wnd[wnd.index('void CUIMainIngameWnd::UpdateBoosterIndicators'):]
cpp=r"""
#include <cassert>
#include <string>
#include <cmath>
#include <cstdio>
#include <map>
using u8=unsigned char;
enum {eIdle,eHidden,eBore,eSprintStart,eSprintEnd,eShowing,eHiding,eFire,eReload,ePrepareDetector,eKick};
enum {kWPN_ZOOM_ALTER=11,CMD_START=1};
bool pending=false, grenade=false, m_AlterZoomAllowed=true;
u8 State=eIdle,next=eIdle;
bool IsPending(){return pending;}
bool IsGrenadeMode(){return grenade;}
bool IsZoomed(){return false;}
bool m_bIsAimAnimationPlaying=false;
u8 GetState(){return State;}
u8 GetNextState(){return next;}
struct {bool m_bIsAltZoomModeNow=false;} m_zoom_params;
bool toggle(int flags){
    switch(kWPN_ZOOM_ALTER){
""" + alt + r"""
    }
    return false;
}
bool blocked(){
""" + busy + r"""
int starts=0;
float DetectorReleaseTime=.3f;
void ShowPreparedDetector(){++starts;DetectorReleaseTime=-1;}
void tick(float motion_curr_time,int m_startedMotionState){
""" + fallback + r"""
}
enum {eBoostHpRestore,eBoostPowerRestore,eBoostRadiationRestore,eBoostBleedingRestore,
      eBoostMaxWeight,eBoostRadiationImmunity,eBoostRadiationProtection,eBoostTelepaticImmunity,
      eBoostTelepaticProtection,eBoostChemicalBurnImmunity,eBoostChemicalBurnProtection};
enum {LA_CYCLIC=1,LA_ONLYALPHA=2,LA_TEXTURECOLOR=4};
struct SBooster {int m_type;float fBoostTime;};
struct CEntityCondition {using BOOSTER_MAP=std::map<int,SBooster>;};
struct CUIStatic {
    bool visible=false,blink=false;
    std::string text;
    void Show(bool v){visible=v;}
    CUIStatic* TextItemControl(){return this;}
    void SetText(const char* s){text=s;}
    void SetColorAnimation(const char*,int){blink=true;}
    void ResetColorAnimation(){blink=false;}
};
void UpdateBoosterProgress(CUIStatic*,const SBooster&){}
using string64=char[64];
#define _valid std::isfinite
#define xr_sprintf std::sprintf
struct CUIMainIngameWnd {
    CUIStatic icons[8];
    CUIStatic *m_ind_boost_health=icons,*m_ind_boost_power=icons+1,*m_ind_boost_rad=icons+2,
      *m_ind_boost_wound=icons+3,*m_ind_boost_weight=icons+4,*m_ind_boost_radia=icons+5,
      *m_ind_boost_psy=icons+6,*m_ind_boost_chem=icons+7;
    void UpdateBoosterIndicators(const CEntityCondition::BOOSTER_MAP&);
};
""" + boost + r"""
int main(){
    assert(toggle(1) && m_zoom_params.m_bIsAltZoomModeNow);
    assert(!toggle(0));
    pending=true;assert(!toggle(1));pending=false;
    grenade=true;assert(!toggle(1));grenade=false;
    assert(toggle(1) && !m_zoom_params.m_bIsAltZoomModeNow);
    m_AlterZoomAllowed=false;assert(!toggle(1));
    for (auto s:{eShowing,eHiding}) {
        State=next=s;assert(!blocked());
        next=eReload;assert(blocked());
        State=eFire;next=s;assert(blocked());
    }
    tick(.299f,ePrepareDetector);assert(!starts);
    tick(.312f,ePrepareDetector);tick(.51f,ePrepareDetector);assert(starts==1);
    DetectorReleaseTime=0.f;tick(.99f,ePrepareDetector);assert(starts==1);
    CUIMainIngameWnd w;CEntityCondition::BOOSTER_MAP effects;
    for(int i=0;i<11;++i)effects[i]={i,2.25f};
    effects[5].fBoostTime=30.2f;
    w.UpdateBoosterIndicators(effects);
    for(int i=0;i<8;++i){
        assert(w.icons[i].visible && w.icons[i].blink==(i!=5));
        assert(w.icons[i].text==(i==5?"31":"3"));
    }
    w.UpdateBoosterIndicators({{0,{eBoostHpRestore,0.001f}}});
    assert(w.icons[0].visible && w.icons[0].text=="1");
    for(int i=1;i<8;++i)assert(!w.icons[i].visible);
    w.UpdateBoosterIndicators({});assert(!w.icons[0].visible);
}
"""
with tempfile.TemporaryDirectory() as tmp:
    path=Path(tmp)/'feedback'
    subprocess.run(['g++','-std=c++20','-fsanitize=address,undefined','-no-pie','-x','c++','-','-o',path],input=cpp.encode(),check=True)
    subprocess.run([path],check=True)
print('PASS alternate sight gating, equip sprint, detector release, eight booster timers and expiry')
