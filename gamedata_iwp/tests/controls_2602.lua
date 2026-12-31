-- Execute the actual one-time migration, including occupied and secondary slots.
local file = assert(io.open(arg[1].."/scripts/bind_stalker_ext.script","rb"))
local src = file:read("*a")
file:close()
local begin = assert(src:find("local function migrate_2602_keys()",1,true))
local finish = assert(src:find("function actor_on_first_update",begin,true))
local migrate = assert(loadstring(src:sub(begin,finish-1).."return migrate_2602_keys"))()
DIK_keys = {DIK_C=1, DIK_B=2, DIK_M=3, DIK_7=4, DIK_6=5, DIK_LMENU=6}
key_bindings = {kSAFEMODE="safemode", kBREATH_HOLD="breath_hold", kWPN_5="wpn_5", kWPN_6="wpn_6"}
action_groups = {agDefault=1}
local function run(b, alternate, fault, pad)
    local done, calls = false, 0
    main_menu = {in_controller_mode=function() return pad end}
    GetRegistryValue = function() return done end
    SetRegistryValue = function(group, name, flag)
        assert(group=="coc_core" and name=="iwp_keys_2602")
        done=flag
    end
    hotkey_action_at = function(key)
        for k,v in pairs(b) do if v==key then return k end end
        return ""
    end
    dik_to_bind = function(key) return hotkey_action_at(key) end
    bind_to_dik = function(id,slot)
        if slot==0 then return b[id] or 0 end
        return alternate==id and 123 or 0
    end
    get_console = function() return {execute=function(_,s)
        calls=calls+1
        if fault==s then return end
        local name,key=s:match("^bind (%S+) k(%S+)$")
        local v=assert(DIK_keys["DIK_"..key])
        b[hotkey_action_at(v)]=nil
        b[name]=v
    end} end
    migrate()
    assert(done==not pad)
    local n=calls
    migrate()
    assert(n==calls and (not pad or n==0))
    return b
end
local b=run({wpn_5=3, artefact=4, quick_bolt=2, safemode=1})
assert(b.safemode==2 and b.quick_bolt==1 and b.artefact==3 and b.wpn_5==4 and b.wpn_6==5 and b.breath_hold==6)
b=run({wpn_5=4,wpn_6=5,quick_bolt=2,wpn_zoom_alter=1})
assert(b.safemode==2 and b.quick_bolt==3 and b.wpn_zoom_alter==1)
b=run({wpn_5=3,artefact=4,quick_bolt=2,safemode=1}, "safemode","bind artefact kM")
assert(b.safemode==1 and b.quick_bolt==2 and b.wpn_5==3 and b.artefact==4)
b=run({quick_bolt=2,wpn_zoom_alter=1,custom=3,other=6,wpn_6=12,wpn_5=13})
assert(b.quick_bolt==2 and b.custom==3 and not b.safemode and not b.breath_hold and b.wpn_5==13 and b.wpn_6==12)
b=run({quick_bolt=2},nil,"bind safemode kB")
assert(b.quick_bolt==2 and not b.safemode)
b=run({quick_bolt=2},"quick_bolt")
assert(b.quick_bolt==2 and not b.safemode)
run({},nil,nil,true)
print("PASS 2602 controls, alternate sight, secondaries, occupied keys, rollback and gamepad")
