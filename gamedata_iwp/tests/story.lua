-- LuaJIT contract tests for 2601. Supply an assembled gamedata directory.
local function src(name)
	local file = assert(io.open(arg[1].."/scripts/"..name..".script", "rb"))
	local data = file:read("*a"):gsub("\r", "")
	file:close()
	assert(loadstring(data, "@"..name))
	return data
end
local function part(file, start, stop)
	local text = src(file)
	local first = assert(text:find(start, 1, true), start)
	local last = assert(text:find(stop, first + 1, true), stop)
	return text:sub(first,last - 1)
end
local function run(body)
	return assert(loadstring(body))()
end
local function eq(a,b) assert(a==b,tostring(a).." differs from "..tostring(b)) end
local hooks, clock, active, locks, calls = {}, 0, false, 0, {}
function RegisterScriptCallback(event,cb) hooks[event] = cb end
function CreateTimeEvent(group,action,seconds,cb) hooks[group..action]=cb end
game = {
	get_game_time = function()
		return {value=clock,diffSec=function(self,other) return self.value-other.value end}
	end,
	translate_string = function(k) assert(k and k~="nil");return k end
}
local talking, current, alive = false, nil, true
local actor = {
	id=function() return 0 end,
	alive=function() return alive end,
	start_hud_animator=function(_,section) calls[#calls+1]=section end,
	is_hud_animator_active=function() return active end,
	object=function(_,s) return s == "good_psy_helmet" end,
	is_talking=function() return talking end,
	give_game_news=function(_,caption,text) assert(not talking);current=text end,
	give_talk_message2=function(_,caption,text) assert(talking);current=text end
}
db={actor=actor}
xr_statistic={actor_statistic={stashes_found=19}}
function GetRegistryValue() return false end
xr_sound={set_sound_play=function() end}
function alife()
	return {
		object=function(_,id) if id==12 then return {m_game_vertex_id=123} end end,
		level_name=function(_,id) eq(id,37);return "l05_bar" end
	}
end
function game_graph()
	return {
		valid_vertex_id=function(_,id) return id==123 end,
		vertex=function(_,id) return {level_id=function()return 37 end} end
	}
end
run(part("news_manager","function treasure_level(","function get_inv_name("))
for _,file in ipairs({"axr_dynamic_spawn","coc_treasure_manager"}) do
	local text=src(file)
	assert(text:find("news_manager.send_treasure(1, xr_statistic.actor_statistic.stashes_found)",1,true))
	assert(text:find("news_manager.send_treasure(0, news_manager.treasure_level(id))",1,true))
	assert(not text:find("send_treasure%([01]%)"))
end
for _,dialog in ipairs({true,false}) do
	talking=dialog
	send_treasure(0,treasure_level(12));eq(current,"st_found_on_location l05_bar")
	send_treasure(1);eq(current,"st_found_all 19")
	send_treasure(1,20);eq(current,"st_found_all 20")
	send_treasure(0,treasure_level(65535));eq(current,"st_found_on_location st_dyn_news_unknown")
end
print("PASS both stash managers, remote graph, missing marker, total, PDA and dialog")
key_bindings={kUSE=52}
local lamps, turned, map = {}, 0, "l10u_bunker"
level={
	name=function()return map end,
	object_by_id=function(id)return lamps[id] end,
	block_action=function(id)eq(id,52);locks=locks+1 end,
	is_block_action=function(id)eq(id,52);return locks>0 end,
	unblock_action=function(id)eq(id,52);locks=locks-1 end
}
function IsInvbox()return false end
run(part("bind_physic_object","local bunker_lamps","class \"generic_physics_binder\""))
bind_physic_object={disable_bunker_lamps=disable_bunker_lamps}
run(part("xr_effects","function disable_lamps(","function find_smart_under_faction_control("))
local function spawn(id,section)
	lamps[id]={
		section=function()return section end,
		id=function()return id end,
		spawn_ini=function()end,
		get_visual_name=function()return "lamp" end,
		get_hanging_lamp=function()return {turn_off=function()turned=turned+1 end} end
	}
	init(lamps[id])
end
spawn(1,"lights_hanging_lamp");spawn(2,"lights_signal_light");spawn(3,"lights_hanging_lamp")
lamps[3]=nil
for i=1,44 do disable_lamps() end
eq(turned,1)
spawn(1,"lights_hanging_lamp");disable_lamps();eq(turned,2)
map="l05_bar";spawn(4,"lights_hanging_lamp");disable_lamps();eq(turned,2)
function remove_item(who,other,p)eq(who,actor);calls[#calls+1]=p[1] end
radar_psy_helmet_anim();radar_sleep_end()
eq(table.concat(calls,","),"psy_helmet_use,good_psy_helmet")
locks=1
block_door_action();block_door_action();eq(locks,2)
unblock_door_action();unblock_door_action();eq(locks,1)
block_door_action();clock=89;eq(hooks.iwp_x8door_lock(),false);eq(locks,2)
clock=90;eq(hooks.iwp_x8door_lock(),true);eq(locks,1)
block_door_action();hooks.actor_on_net_destroy();eq(locks,1)
print("PASS repeated switch, late lamps, helmet callback, X8 lock ownership, timer and teardown")
local count, rolls = 0, 0
utils={load_var=function()end, se_obj_load_var=function()end}
MutantLootEnable=true
function get_hud()return true end
function get_pickups_count() rolls=rolls+1;return count end
local corpse={id=function()return 6 end,name=function()return "dog" end,alive=function()return false end}
run(part("itms_manager","local harvest_left = 0","function on_game_start()")..
	part("itms_manager","function monster_on_actor_use_callback(","local looted_ids")..
	"\nreset_harvest=clear_harvest")
for n=0,6 do
	calls={};count=n
	eq(monster_on_actor_use_callback(corpse,actor),n)
	eq(rolls,n+1)
	for i=1,n+3 do harvest_next() end
	eq(#calls,n==0 and 0 or n+1)
	if n>0 then eq(calls[1],"harvest_knife") end
	for i=2,#calls do eq(calls[i],"harvest_pickup") end
end
calls={};active=true;monster_on_actor_use_callback(corpse,actor);eq(#calls,0);eq(rolls,7)
active=false;monster_on_actor_use_callback(corpse,actor);reset_harvest();harvest_next();eq(#calls,1)
monster_on_actor_use_callback(corpse,actor);alive=false;harvest_next();alive=true;harvest_next();eq(#calls,2)
param_ini={section_exist=function(_,s)return s=="harvest_knife_wpn_knife_m9" end}
run(part("animator_callbacks","function modify_harvest_knife_sect(","function spawn_trash("))
for _,knife in ipairs({"wpn_knife_m9","unsupported",false}) do
	actor.item_in_slot=function(_,i)eq(i,1);return knife and {section=function()return knife end} end
	eq(modify_harvest_knife_sect("harvest_knife"),knife=="wpn_knife_m9" and "harvest_knife_wpn_knife_m9" or "harvest_knife_wpn_knife")
end
print("PASS 0-6 pickups, one reward roll, knife fallback, busy animator, death and reset")
local storm=run(part("psi_storm_manager","local function storm_electronics(","class \"CPsiStormManager\"").."return storm_electronics")
local self, counter = {}, 2
function level.electronics_break()counter=counter+1;return true end
function level.electronics_restore()counter=counter-1;return true end
for i=1,300 do storm(self,0,7.5,0)end
eq(counter,5)
storm(self,1,7.5,1);eq(counter,6)
storm(self,0,2,0);eq(counter,3)
storm(self,0,0,0);eq(counter,2)
print("PASS storm electronics bounded, owned contribution released")
