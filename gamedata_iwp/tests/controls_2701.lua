local function read(path)
    local f = assert(io.open(arg[1].."/"..path, "rb"))
    local s = f:read("*a")
    f:close()
    return s
end
for _,sub in ipairs({"", "ixray_settings/"}) do
    local keys = {}
    for cmd,key in read("configs/"..sub.."default_controls.ltx"):gmatch("bind (%S+) (%S+)") do
        if key == "kC" or key == "mouse3" then
            assert(not keys[key])
            keys[key] = cmd
        end
    end
    assert(keys.kC=="wpn_zoom_alter" and keys.mouse3=="quick_bolt")
end
local src = read("scripts/bind_stalker_ext.script")
local begin = assert(src:find("local function migrate_2701_keys()",1,true))
local finish = assert(src:find("function actor_on_first_update",begin,true))
local migrate = assert(loadstring(src:sub(begin,finish-1).."return migrate_2701_keys"))()
DIK_keys={DIK_C=1,MOUSE_3=2}
action_groups={agDefault=1}
for test=0,7 do
    local bindings = {quick_bolt=1,wpn_zoom_alter=2}
    if test==1 then bindings.quick_bolt=3 end
    if test==2 then bindings.wpn_zoom_alter=3 end
    if test==3 then bindings.quick_bolt,bindings.wpn_zoom_alter=2,1 end
    local initial = {bindings.quick_bolt,bindings.wpn_zoom_alter}
    local done, writes=false,0
    main_menu={in_controller_mode=function() return test==4 end}
    function GetRegistryValue(name,key)
        assert(name=="coc_core" and key=="iwp_keys_2701")
        return done
    end
    function SetRegistryValue(_,_,value) done=value end
    function hotkey_action_at(key)
        for cmd,v in pairs(bindings) do if v==key then return cmd end end
        return ""
    end
    dik_to_bind=hotkey_action_at
    function bind_to_dik(cmd,index)
        if index==0 then return bindings[cmd] end
        if (test==5 and cmd=="quick_bolt") or (test==6 and cmd=="wpn_zoom_alter") then return 9 end
        return 0
    end
    function get_console()
        return {execute=function(_,line)
            writes=writes+1
            if test==7 and writes==2 then return end
            local cmd,key=line:match("^bind (%S+) (%S+)$")
            local value=assert(({kC=1,mouse3=2})[key])
            bindings[hotkey_action_at(value)]=nil
            bindings[cmd]=value
        end}
    end
    migrate()
    if test==0 then
        assert(done and bindings.quick_bolt==2 and bindings.wpn_zoom_alter==1)
        bindings.quick_bolt,bindings.wpn_zoom_alter=1,2
        migrate()
        assert(writes==2)
    else
        assert(bindings.quick_bolt==initial[1] and bindings.wpn_zoom_alter==initial[2])
        assert(writes==(test==7 and 4 or 0))
        assert(done==(test~=4 and test~=7))
    end
end
print("PASS 2701 controls in both profiles, custom keys, secondaries, rollback and gamepad")
