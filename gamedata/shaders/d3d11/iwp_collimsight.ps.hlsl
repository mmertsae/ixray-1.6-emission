#include "common.hlsli"
#include "iwp_reticle.hlsli"

uniform float4 ui_emissive_tint;

struct v2p
{
    float4 hpos : SV_Position;
    float2 tc0 : TEXCOORD0; // base
    float4 c0 : COLOR0; // sun
};

// Pixel
float4 main(v2p I) : SV_Target
{
    float4 t_base = s_base.Sample(smp_base, iwp_reticle_uv(I.tc0, I.hpos.xy));
    float4 Color = GammaToLinear(float4(t_base.xyz, t_base.w * I.c0.w));
    Color.xyz *= ui_emissive_tint.xyz;
    return Color;
}
