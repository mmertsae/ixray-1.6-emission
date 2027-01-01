"""Compile the actual IWP FOV branches with small test doubles."""
from pathlib import Path
import subprocess,sys,tempfile
x=Path(sys.argv[1] if len(sys.argv)>1 else '.')/'src/xrGame'
def extract(file,start,end):
    src=(x/file).read_bytes().decode('latin1').replace('\r','')
    begin=src.index(start)
    return src[begin:src.index(end,begin+len(start))]
code=r'''
#include <algorithm>
#include <cassert>
#include <cmath>
#include <cstdio>
float g_AdsFov=0, g_fov=90, g_base_fov=90, psHUD_FOV_def=65;
int eacFreeLook=7,cam_active=1;
struct CHudItem {
    float m_fHudFov=0, m_fHudFovFactor=1.08f;
    float GetHudFov();
};
struct CWeapon : CHudItem {
    using inherited=CHudItem;
    float m_HudFovZoom=0,m_fHudFovZoomFactor=1,m_fHudFovGLZoomFactor=1;
    bool ConfigurableAimFov=true, scoped=false, binocular=false, texture=false, lens=false, gl=false, zoom=false;
    struct { float m_fZoomRotationFactor=0; } m_zoom_params;
    bool cast_weapon_binoculars(){return binocular;}
    bool ZoomTexture(){return texture;}
    bool IsScopeAttached(){return scoped;}
    bool IsLensedScopeInstalled() const{return lens;}
    bool IsGrenadeMode() const{return gl;}
    bool IsZoomed(){return zoom;}
    bool Allow3DScopes(){return true;}
    float GetAimFactor(){return m_zoom_params.m_fZoomRotationFactor;}
    bool collimator=false,alt=false;
    bool IsCollimatorInstalled() const{return scoped&&collimator;}
    bool IsAltZoomed() const{return alt;}
    bool UsesUnmagnifiedSight() const;
    bool UsesAimFovSettings();
    float GetHudFov();
};
struct {float fFOV=45;} Device;
'''
code+=extract('HudItem.cpp','float CHudItem::GetHudFov()', 'void CHudItem::PlaySoundIfExist')
code+=extract('Weapon.cpp','bool CWeapon::UsesUnmagnifiedSight()', 'const CameraRecoil& CWeapon::getCameraRecoil')
code+='float aim(CWeapon* pWeapon){\n'
code+=extract('Actor.cpp','if (eacFreeLook != cam_active && pWeapon && (pWeapon->IsZoomed() || pWeapon->GetAimFactor()', 'if (eacFreeLook != cam_active && pWeapon && pWeapon->IsZoomed() && (!pWeapon->ZoomTexture()')
code+=r'''
    return -1;
}
bool same(float a, float b){return fabs(a-b)<1e-4;}
int main(){
    CWeapon w;
    for(float aimWorld:{0.f,4.f,60.f,105.f}){
        g_AdsFov=aimWorld;
        for(int i=0;i<=10;++i){
            float u=i*.1f;
            w.m_zoom_params.m_fZoomRotationFactor=u;
            w.zoom=true;
            float expectedWorld=90+((aimWorld>=5?aimWorld:90)-90)*u;
            float expectedHud=1.08f*65;
            assert(same(w.GetHudFov(),expectedHud));
            assert(same(aim(&w),expectedWorld));
            w.zoom=false;
            assert(same(w.GetHudFov(),expectedHud));
            if(i)assert(same(aim(&w),expectedWorld));
        }
    }
    w.zoom=true;
    for(bool* flag : {&w.texture,&w.binocular,&w.scoped,&w.lens}){
        *flag=true;
        assert(!w.UsesAimFovSettings() && aim(&w)==-1);
        *flag=false;
    }
    w.ConfigurableAimFov=false;
    assert(!w.UsesAimFovSettings() && same(w.GetHudFov(),32.5f));
    w.ConfigurableAimFov=true;
    cam_active=eacFreeLook;
    assert(aim(&w)==-1);
    w.m_fHudFov=72;
    assert(same(w.GetHudFov(),72*1.08f));
    cam_active=1;
    w.scoped=w.collimator=true;
    w.m_fHudFov=0;
    psHUD_FOV_def=52;
    w.m_fHudFovFactor=1;
    g_AdsFov=82;
    for(float world : {67.5f,78.f,80.f,100.f}){
        g_fov=world;
        for(bool zooming : {false,true}){
            w.zoom=zooming;
            for(int i=0;i<=100;++i){
                w.m_zoom_params.m_fZoomRotationFactor=.01f*i;
                assert(w.UsesUnmagnifiedSight());
                if(zooming||i)assert(same(aim(&w),world));
                assert(same(w.GetHudFov(),52.f));
            }
        }
    }
    w.alt=true;w.lens=true;
    assert(w.UsesUnmagnifiedSight());
    w.gl=true;assert(!w.UsesUnmagnifiedSight());
    w.gl=w.alt=w.lens=false;
    for(bool* flag : {&w.gl,&w.lens}){
        *flag=true;
        assert(!w.UsesUnmagnifiedSight());
        *flag=false;
    }
    w.ConfigurableAimFov=false;
    assert(!w.UsesUnmagnifiedSight());
    puts("PASS 808 collimator transitions at four camera angles, grenade launcher, 1x backup sights and lens exclusions");
    puts("PASS shared HUD FOV, defaults, 44 aim samples each way, optics, free look and per-weapon override");
}
'''
with tempfile.TemporaryDirectory() as d:
    f=Path(d)/'aim.cpp'
    f.write_bytes(code.encode('latin1'))
    subprocess.run(['g++','-std=c++17','-no-pie','-fsanitize=address,undefined',str(f),'-o',str(f.with_suffix(''))],check=True)
    subprocess.run([str(f.with_suffix(''))],check=True)
