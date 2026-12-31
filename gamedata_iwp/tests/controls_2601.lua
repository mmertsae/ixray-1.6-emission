-- Exercise both old primary pairs, rollback, manual bindings and menu hints.
local function section(name, first, last, ret)
    local f = assert(io.open(arg[1] .. "/scripts/" .. name .. ".script", "rb"))
    local source = f:read("*a"):gsub("\r", "")
    f:close()
    local start = assert(source:find(first,1,true))
    return assert(loadstring(source:sub(start,assert(source:find(last,start,true))-1) .. (ret or "")))()
end
local migrate = section("bind_stalker_ext", "local function migrate_2601_keys()", "function actor_on_first_update", "return migrate_2601_keys")
DIK_keys = {DIK_T=1, DIK_H=2, DIK_X=3, DIK_LSHIFT=4, DIK_F10=5}
action_groups = {agDefault=1}
local function run(custom, secondary, failure, controller)
    local binds = {clear_gasmask=2,quick_grenade=1,accel=4,sprint_toggle=3,cam_2=5}
    if custom then binds.accel=6;binds.cam_2=7 end
    local done = false
    main_menu = {in_controller_mode=function() return controller end}
    GetRegistryValue = function() return done end
    SetRegistryValue = function(section, name, flag)
        assert(section=="coc_core" and name=="iwp_keys_2601"); done=flag
    end
    hotkey_action_at = function(key)
        for k,v in pairs(binds) do if v==key then return k end end
        return ""
    end
    dik_to_bind = function(key,grp) assert(grp==1);return hotkey_action_at(key) end
    bind_to_dik = function(id,idx)
        if idx==0 then return binds[id] end
        return secondary and id=="quick_grenade" and 8 or 0
    end
    local calls=0
    get_console = function() return {execute=function(_,s)
        calls=calls+1
        if s=="unbind cam_2" then binds.cam_2=nil;return end
        if failure and s=="bind quick_grenade kH" then return end
        local id,key=s:match("^bind (%S+) k(%S+)$")
        local val=assert(DIK_keys["DIK_"..key])
        binds[hotkey_action_at(val)]=nil
        binds[id]=val
    end} end
    migrate()
    if controller then assert(not done and calls==0);return end
    assert(done)
    local old = secondary or failure
    assert(binds.quick_grenade==(old and 1 or 2) and binds.clear_gasmask==(old and 2 or 1))
    assert(binds.accel==(custom and 6 or 3) and binds.sprint_toggle==(custom and 3 or 4))
    if custom then assert(binds.cam_2==7) else assert(binds.cam_2==nil) end
    local before=calls
    migrate()
    assert(calls==before)
end
for i=0,15 do run(i%2==1, math.floor(i/2)%2==1, math.floor(i/4)%2==1, i>=8) end
options_dialog={}
game={translate_string=function(k) return k.."\nOld defaults" end}
main_menu={in_controller_mode=function() return false end}
section("ui_mm_opt_main","local option_hints =", "function options_dialog:Update()")
local shown,msg=false,nil
options_dialog.iwp_hint={Show=function(_,v)shown=v end,SetText=function(_,v)msg=v end}
local hover={IsShown=function() return true end, IsCursorOverWindow=function() return true end}
options_dialog:UpdateIwpHint({focusList={{false,false,hover,"ads_fov"}}})
assert(shown and msg=="iwp_hint_ads_fov")
options_dialog:UpdateIwpHint({focusList={}})
assert(not shown)
print("PASS 16 binding profiles, rollback, mouse hints and tab changes")
