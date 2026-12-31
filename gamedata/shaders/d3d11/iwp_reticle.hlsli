// Project the UV origin in pixels. Equalize both axes about the mark, preserving
// its area, roll and handedness. Keep off-axis and hip-fire parallax intact.
uniform float4 m_hud_params;
uniform float4 scaled_screen_res;

float2 iwp_reticle_uv(float2 uv, float2 pixel)
{
    float2 dx = ddx(uv);
    float2 dy = ddy(uv);
    float det = dx.x * dy.y - dx.y * dy.x;
    float area = abs(det);
    if (area < 1e-12f || m_hud_params.w <= 0.85f)
        return uv;

    float2 d = uv - 0.5f;
    float2 fromMark = float2(d.x * dy.y - d.y * dy.x, d.y * dx.x - d.x * dx.y) / det;
    float2 fromAim = pixel - 0.5f * scaled_screen_res.xy;
    float error = length(fromAim - fromMark) * scaled_screen_res.w;
    float blend = smoothstep(0.85f, 1.0f, m_hud_params.w) * (1.0f - smoothstep(0.009f, 0.026f, error));
    float2 u = normalize(float2(dx.x, dy.x));
    float2 v = sign(det) * float2(-u.y, u.x);
    float2 roundUV = 0.5f + sqrt(area) * float2(dot(fromAim, u), dot(fromAim, v));
    return lerp(uv, roundUV, blend);
}
