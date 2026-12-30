-- LuaJIT tests for IWP P01f. Execute the shipped functions with a simulated actor.
local function script(name)
    local f = assert(io.open(arg[1].."/scripts/"..name..".script","rb"))
    local text = f:read("*a"):gsub("\r","")
    f:close()
    return text
end
local function part(file, first, last, extra)
    local src = script(file)
    local start = assert(src:find(first,1,true), first)
    local finish = assert(src:find(last,start+1,true),last)
    return assert(loadstring(src:sub(start,finish-1)..(extra or ""), "@"..file))()
end
local state, calls, tick = {}, {}, 0
local function eq(a,b) assert(a == b,tostring(a).." ~= "..tostring(b)) end
function time_global() return tick end
function RegisterScriptCallback(n,cb) assert(cb,n); calls[n] = cb end
function SendScriptCallback(n,...) if calls[n] then return calls[n](...) end end
function GetRegistryValue(n,k,d) if state[k] == nil then return d end return state[k] end
function SetRegistryValue(n,k,v) state[k] = v end
local sim = {object = function() end}
function alife() return sim end
local x, live = 0,true
local function pos(n)
    return {x=n, distance_to_sqr=function(self,p) return (self.x-p.x)^2 end}
end
db={actor={position=function() return pos(x) end, alive=function()return live end, id=function()return 0 end},storage={}}
local smart,gvid
function set_start_position_from_smart(v) smart=v end
function set_start_game_vertex_id(v) gvid=v end
function get_console() return {} end
part("bind_stalker_ext","function actor_on_net_spawn()", "function actor_on_net_destroy")
for _,origin in ipairs({"bar_visitors","agr_smart_terrain_1_6_near_2"}) do
    smart,gvid=origin,743
    actor_on_net_spawn()
    eq(smart,"");eq(gvid,0)
    for _,dest in ipairs({425,311,743}) do
        local result=(smart == origin or gvid~=0) and 743 or dest
        eq(result,dest)
        actor_on_net_spawn()
    end
end
print("PASS spawn override cleared for both reported starts and six simulated reloads")
local migrate=part("bind_stalker_ext","local function migrate_weapon_keys()", "function actor_on_first_update", "return migrate_weapon_keys")
key_bindings={kWPN_5=5,kWPN_7=7}
DIK_keys={DIK_5=34,DIK_M=16}
local function profile(k5,k7,sec5,sec7,busy,fail,expected)
    state.iwp_keys_p01f=nil
    local keys = {[5]={[0]=k5,sec5},[7]={[0]=k7,sec7}}
    function bind_to_dik(act,index) return keys[act][index] end
    function hotkey_action_at(d,context)
        eq(context,"game")
        if d==34 then return k5==34 and "wpn_5" or "" end
        return busy and "custom1" or ""
    end
    local executed=0
    function get_console() return {execute=function(_,s)
        local n,d=s:match("^bind wpn_(%d) k(%w)$")
        if not (fail and n=="7") then keys[tonumber(n)][0]=DIK_keys["DIK_"..d] end
        executed=executed+1
    end} end
    migrate()
    eq(keys[5][0],expected and 16 or k5); eq(keys[7][0],expected and 34 or k7)
    eq(keys[5][1],sec5);eq(keys[7][1],sec7)
    if expected then eq(executed,2) elseif fail then eq(executed,3) else eq(executed,0) end
    if not fail then migrate();eq(executed,expected and 2 or 0) end
end
profile(34,0,0,0,false,false,true)
profile(34,0,0,0,true,false,false)
profile(34,0,0,0,false,true,false)
profile(34,44,0,0,false,false,false)
profile(34,0,4,0,false,false,false)
profile(34,0,0,4,false,false,false)
profile(16,34,0,0,false,false,false)
print("PASS seven keyboard profiles including secondary bindings, conflicts and rollback")
local active, stopped, sounds = nil,0,0
game = {
    has_active_tutorial=function()return active~=nil end,
    active_tutorial_name=function()return active end,
    start_tutorial=function(n)assert(not active);active=n end,
    stop_tutorial=function()active=nil;stopped=stopped+1 end,
    translate_string=function(s)return s end
}
function play_cache_sounds()sounds=sounds+1 end
campfires_all={}
part("bind_campfire","local target_id","function bind(obj)")
bind_campfire={on_game_start=on_game_start}
_G_actor_on_before_hit=function()end
_G_on_before_level_changing=function()end
this={main_menu_on_init=function()end,main_menu_on_quit=function()end}
part("axr_main","function on_game_start()","function main_menu_on_init(menu)\n\t")
on_game_start()
local function fire(id,p)
    local lit=false
    local f={is_on=function()return lit end,turn_on=function()lit=true end,turn_off=function()lit=false end}
    campfires_all[id]={campfire=f,object={position=function()return pos(p)end}}
    return f
end
local a,b=fire(12,0),fire(13,1)
local function step(n)tick=tick+151;x=n;calls.actor_on_update()end
step(3);eq(active,nil)
step(.9);eq(active,"tutorial_campfire_ignite")
use_campfire();use_campfire();eq(sounds,1);assert(b:is_on() and not a:is_on())
active=nil;step(.9);eq(active,"tutorial_campfire_extinguish");use_campfire();eq(sounds,2);assert(not b:is_on())
active=nil;step(0);x=3;use_campfire();eq(sounds,2);step(3);eq(active,nil)
active="story";step(0);step(3);eq(active,"story");active=nil
step(0);campfires_all={};step(0);eq(active,nil)
print("PASS nearest campfire, use twice, extinguish, leave, unrelated tutorial and despawn")
local fresh=true
local variables,sv,spawns,notices,stats={}, {},0,0,0
local function monster(id,c,alive)
    return {id=function()return id end,alive=function()return alive end,clsid=function()return c end,name=function()return "m"..id end}
end
clsid={dog_s=3,crow=4,gigant_s=5,rat_s=6}
utils={
    load_var=function(o,k)return variables[o:id()] end,
    save_var=function(o,k,v)variables[o:id()]=v end,
    se_obj_load_var=function(id)return sv[id] end,
    se_obj_save_var=function(id,n,k,v)sv[id]=v end
}
alun_utils={collect_section=function(_,s)assert(s=="dog" or s=="crow" or s=="gigant");return {"dog_tail,1,1"} end,
str_explode=function()return {"dog_tail","1","1"}end}
function system_ini()return {}end
function ini_file()
    return {section_exist=function(_,n)return n=="dog" or n=="crow" or n=="gigant" end}
end
function clsid_monster_to_string(o,c)return ({[3]="dog",[5]="pseudo_gigant"})[c or o:clsid()]end
function has_alife_info()return false end
function get_hud()return fresh end
function SetHudMsg()notices=notices+1 end
function sim:create()spawns=spawns+1;return {id=spawns} end
xr_corpse_detection={set_valuable_loot=function()end}
xr_statistic={inc_counter=function()stats=stats+1 end}
news_manager={relocate_item=function()end}
game.get_game_time=function()return {diffSec=function()return 7300 end}end
ini=ini_file();MutantLootEnable=true;MutantLootEnableUI=false;MutantLootDecayTime=7200
part("itms_manager","function loot_mutant(","function is_weapon(")
local register=assert(script("itms_manager"):match('RegisterScriptCallback%("monster_on_actor_use_callback",monster_on_actor_use_callback%)'))
assert(loadstring(register))()
local function use(o,w)SendScriptCallback("monster_on_actor_use_callback",o,w or db.actor) end
local dog=monster(1,3,false)
use(monster(2,3,true));use(dog,monster(9,3,true));eq(spawns,0)
fresh=false;use(dog);eq(variables[1],nil);fresh=true
use(dog);use(dog);eq(spawns,1);eq(stats,1);assert(sv[1])
variables={};use(dog);eq(spawns,1);assert(variables[1])
db.storage[2]={death_time=1};use(monster(2,3,false));eq(spawns,1);eq(notices,1)
use(monster(3,4,false));use(monster(3,4,false));eq(spawns,2)
use(monster(4,5,false));eq(spawns,3)
use(monster(5,77,false));eq(spawns,3)
print("PASS actor-only mutant use, duplicate use, reload, decay, crow, giant, unknown species and no HUD")
local order={}
db.offline_objects={}
alife_storage_manager={get_state=function()return {}end}
function unregister_story_object_by_id(id)end
actor_stats={remove_from_ranking=function(id)table.insert(order,id)end}
cse_alife_human_stalker={on_unregister=function(self)table.insert(order,"cleanup") end}
se_stalker={}
part("se_stalker","function se_stalker:on_unregister()", "function se_stalker:on_spawn()")
for id=1,4 do
    se_stalker.on_unregister({id=id,smart_terrain_id=function()return 65535 end})
    eq(order[id*2-1],id);eq(order[id*2],"cleanup")
end
print("PASS ranking removal precedes all simulated server unregister events")
