-- LuaJIT tests for IWP P01g. Execute the shipped functions with a simulated actor.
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
save_extension=function() return '.scop' end
local root=arg[1].."/scripts/"
alife_storage_manager=setmetatable({},{__index=_G})
setfenv(assert(loadfile(root.."alife_storage_manager.script")),alife_storage_manager)()
local asm=alife_storage_manager
local data=asm.get_state()
local save=part("alife_storage_manager","local function save_online","-- called from engine!","return save_online")
local objects,server={},{}
local function trap() error("No such operator [__eq] defined in class [game_object]") end
local function wrapper(o) return setmetatable({},{__index=o, __eq=trap}) end
local x,y=wrapper({}),wrapper({})
local passed,message=pcall(function() return x == y end)
assert(not passed and message:find("__eq",1,true))
db={storage={},add_obj=function(o)db.storage[o:id()].object=wrapper(o) end}
level={object_by_id=function(id)return objects[id]end}
USE_MARSHAL=true
motivator_binder={}
local ok=false
object_binder={net_spawn=function()return ok end,reinit=function()end}
function alife_object(id)return server[id]end
function time_global()return 1234 end
function empty_table()return {} end
local writes,body=0,0
xr_sound={npc_save_state=function(id,t)assert(data.game_object[id]==t) writes=writes+1 end}
trade_manager={save_state=function(id,t)assert(data.game_object[id]==t)end}
release_body_manager={get_release_body_manager=function()return {moving_dead_body=function()body=body+1 end}end}
part("xr_motivator","function motivator_binder:reinit()","function motivator_binder:on_item_take")
local function create(id,n)
 local o={n=n}
 function o:id() assert(not self.invalid,"invalid ID read")return id end
 function o:name() assert(not self.invalid,"invalid name read")return self.n end
 function o:alive()return false end
 function o:section()return "stalker_azazel" end
 function o:enable_vision(v) assert(not v)end
 function o:death_sound_enabled(v) assert(not v)end
 function o:set_character_icon(v)self.icon=v end
 objects[id]=wrapper(o)
 local b=setmetatable({object=wrapper(o)},{__index=motivator_binder})
 b:reinit()
 return b
end
for id=1,17 do
 local b=create(id,"dead"..id)
 ok=id%2==1
 assert(not b:net_spawn({}))
 getmetatable(b.object).__index.invalid=true objects[id]=nil
 assert(not b.st.iwp_writer)
end
for id,t in pairs(db.storage) do save(id,t,data) end
assert(writes==0)
local b=create(19,"mimic")
ok=true
server[19]={id=19,name=function()return "mimic"end}
asm.get_se_obj_state(server[19],true).icon_name="test_icon"
assert(b:net_spawn({}) and b.st.iwp_writer and b.object.icon=="test_icon" and body==1)
save(19,b.st,data)
assert(writes==1 and data.game_object[19].name=="mimic")
getmetatable(b.object).__index.invalid=true objects[19]=nil
save(19,b.st,data)
objects[19]={name=function()return 'other' end}
save(19,b.st,data)
assert(writes==1)
local sb=server[19]
sb.name=function()return "successor" end
assert(not asm.find_se_obj_state(19,"successor") and not asm.get_se_obj_state(sb))
assert(not asm.get_se_obj_state(sb,true).icon_name)
local c=create(19,"successor")
assert(c:net_spawn({}))
save(19,c.st,data)
assert(writes==2 and data.game_object[19].name=="successor")
for _,file in ipairs({"xr_motivator","bind_monster","bind_trader"})do
 local s=script(file)
 assert(not s:find('RegisterScriptCallback("save_state",self)',1,true))
 assert(s:find("self.st.iwp_writer = nil",1,true) and s:find("self.st.iwp_writer = write_online",1,true))
end
print("PASS 17 failed spawns, Azazel corpse, client removal, reused ID and independent save state")

local count=0
for _,spec in ipairs({{"xr_motivator","motivator_binder","on_item_take"},{"bind_monster","generic_object_binder","net_destroy"},{"bind_trader","trader_object_binder","net_destroy"}})do
 local name=spec[2]
 _G[name]={}
 spawn_online=function()return true end
 write_online=function(obj) assert(obj:id()==42) count=count+1 end
 part(spec[1],"function "..name..":net_spawn","function "..name..":"..spec[3])
 local o={id=function()return 42 end,name=function()return "spawned" end}
 for i=1,56 do
  local b={object=wrapper(o),st={object=wrapper(o)}}
  objects[42]=wrapper(o)
  db.storage[42]=b.st
  assert(_G[name].net_spawn(b,{}) and b.st.iwp_writer==write_online)
  save(42,b.st,data)
  db.storage[42]={}
  save(42,b.st,data)
 end
end
assert(count==168)
print("PASS 168 proxy comparisons avoided in actual spawn handlers and saves, stale state rejected")
