"""Check reticle projection with synthetic shader derivatives, optionally compile materials with DXC."""
from pathlib import Path
import subprocess
import sys
import tempfile

root = Path(sys.argv[1] if len(sys.argv) > 1 else "gamedata") / "shaders/d3d11"
shader = (root / "iwp_reticle.hlsli").read_text()
materials = ("models_reflex_reticle", "base_lplanes_fft", "iwp_collimsight")
for name in materials:
    text = (root / (name + ".ps.hlsl")).read_text("latin1")
    assert '#include "iwp_reticle.hlsli"' in text and "iwp_reticle_uv(" in text
assert '"iwp_collimsight"' in (root/"models_collimsight.lua").read_text("latin1")
cpp = r"""
#include <algorithm>
#include <cassert>
#include <cmath>
#include <cstdio>
using std::abs;
using std::sqrt;
#define uniform
struct float2 {
    float x,y;
    float2(float x=0,float y=0):x(x),y(y){}
    float2 operator-(float2 v)const{return {x-v.x,y-v.y};}
    float2 operator-(float n)const{return {x-n,y-n};}
    float2 operator/(float n)const{return {x/n,y/n};}
};
float2 operator+(float n,float2 v){return {v.x+n,v.y+n};}
float2 operator*(float n,float2 v){return {v.x*n,v.y*n};}
struct float4 {float2 xy;float z,w;};
float2 stepX,stepY;
float2 ddx(float2){return stepX;}
float2 ddy(float2){return stepY;}
float dot(float2 u,float2 v){return u.x*v.x+u.y*v.y;}
float length(float2 u){return sqrt(dot(u,u));}
float2 normalize(float2 u){return u/length(u);}
float sign(float f){return f>=0?1.f:-1.f;}
float smoothstep(float a,float b,float x){float t=std::clamp((x-a)/(b-a),0.f,1.f);return t*t*(3-2*t);}
float2 lerp(float2 a,float2 b,float t){return {a.x+t*(b.x-a.x),a.y+t*(b.y-a.y)};}
""" + shader + r"""
int main(){
    int count=0;
    for(auto res : {float2(1024,768),float2(1920,1080),float2(3440,1440),float2(3840,2160)}){
        scaled_screen_res={res,1/res.x,1/res.y};
        for(float angle:{0.f,1.5708f,.7854f,-.24f}){
            float c=std::cos(angle),s=std::sin(angle);
            for(auto scale : {float2(1,1),float2(.74f,1.21f),float2(.9f,-.85f),float2(-1.64f,.91f)}){
                stepX={scale.x*c/res.x,-scale.y*s/res.y};
                stepY={scale.x*s/res.x,scale.y*c/res.y};
                float area=abs(stepX.x*stepY.y-stepX.y*stepY.x);
                for(auto p:{float2(0,0),float2(1,-4),float2(12,0),float2(0,12),float2(5,12)}){
                    float2 pixel(res.x*.5f+p.x,res.y*.5f+p.y);
                    auto sample=[&](float2 delta){
                        float2 local=p-delta;
                        return float2(.5f+local.x*stepX.x+local.y*stepY.x,.5f+local.x*stepX.y+local.y*stepY.y);
                    };
                    float2 uv=sample({1,4});
                    m_hud_params.w=0;
                    assert(length(iwp_reticle_uv(uv,pixel)-uv)==0);
                    m_hud_params.w=1;
                    float2 corrected=iwp_reticle_uv(uv,pixel);
                    assert(abs(length(corrected-.5f)-sqrt(area)*length(p))<1e-6f);
                    float2 offAxis=sample({res.y*.06f,0});
                    assert(length(iwp_reticle_uv(offAxis,pixel)-offAxis)<1.e-6f);
                    m_hud_params.w=.925f;
                    assert(length(iwp_reticle_uv(uv,pixel)-lerp(uv,corrected,.5f))<1.e-6f);
                    ++count;
                }
            }
        }
    }
    stepX=stepY={};m_hud_params.w=1;
    assert(length(iwp_reticle_uv({.2f,.3f},{})-float2(.2f,.3f))==0);
    printf("PASS %d reticle samples, hip, full aim, roll, mirrored UV, off-axis and singular gradients\n",count);
}
"""
with tempfile.TemporaryDirectory() as work:
    exe = Path(work) / "reticle"
    subprocess.run(["g++","-std=c++17","-no-pie","-fsanitize=address,undefined","-x","c++","-","-o",exe],
                   input=cpp.encode(), check=True)
    subprocess.run([exe], check=True)
    if len(sys.argv)>2:
        variants = [[], ["USE_MSAA=1","MSAA_SAMPLES=4"], ["USE_DX11=1","USE_HBAO=1","USE_SOFT_WATER=1"],
                    ["USE_DX11=1","USE_FGI=1","USE_MSAA=1","MSAA_SAMPLES=2","USE_BUMP=1"]]
        for name in materials:
            for variant in variants:
                subprocess.run([sys.argv[2],"-E","main","-T","ps_6_0","-HV","2016","-Gec","-Fo",exe.with_suffix(".dxil"),
                                *["-D"+d for d in variant],root/(name+".ps.hlsl")], check=True)
        print("PASS twelve DXC shader builds")
