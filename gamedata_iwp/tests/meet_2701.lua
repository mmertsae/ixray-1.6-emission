local function script(name)
    local path=arg[1].."/scripts/"..name..".script"
    assert(loadfile(path))
    local file=assert(io.open(path,"rb"))
    local text=file:read("*a")
    file:close()
    return text
end
local function loadpart(s,first,last)
    local i=assert(s:find(first,1,true))
    local j=assert(s:find(last,i,true))
    assert(loadstring(s:sub(i,j-1)))()
end
xr_conditions=_G
Cmeet_manager={}
local meet=script("xr_meet")
for _,s in ipairs({meet,script("gulag_general")}) do
    assert(not s:find("actor_has_weapon",1,true))
    assert(s:find("=actor_weapon_raised} threat_na",1,true))
end
loadpart(script("xr_conditions"),"function actor_has_weapon (","function actor_active_detector(")
loadpart(meet,"function Cmeet_manager:relax_if_lowered()","function Cmeet_manager:update_state()")
assert(meet:find("self:relax_if_lowered()",1,true)<meet:find("self.current_distance = nil",meet:find("self:relax_if_lowered()",1,true),true))
game_object={friend=0,neutral=1,enemy=2}
function IsWeapon(obj) return obj.weapon end
local actor={active_item=function(a)return a.item end,IsSafemode=function(a)return a.lowered end}
db={actor=actor}
state_mgr={
    get_state=function(n)return n.state end,
    set_state=function(n,s)n.state=s n.count=n.count+1 end,
    is_npc_in_combat=function(n)return n.combat end
}
for i=0,7 do
    local npc={state=i==6 and "wounded" or "threat_na", combat=i==4,count=0,
        best_enemy=function() if i==3 then return {} end end,
        relation=function() return i==2 and 2 or i==1 and 0 or 1 end}
    local manager=setmetatable({npc=npc,weapon_threat=i~=5},{__index=Cmeet_manager})
    actor.item={weapon=true}
    actor.lowered=false
    assert(actor_weapon_raised(actor,npc))
    manager:relax_if_lowered()
    assert(npc.count==0)
    actor.lowered=i~=7
    assert(actor_has_weapon(actor,npc))
    assert(actor_weapon_raised(actor,npc)==(i==2 or i==3 or i==4 or i==7))
    manager:relax_if_lowered()
    manager:relax_if_lowered()
    assert(npc.count==(i<2 and 1 or 0))
    if i<2 then assert(npc.state=="idle") end
    actor.lowered=false
    assert(actor_weapon_raised(actor,npc))
    actor.item=nil
    assert(not actor_weapon_raised(actor,npc))
end
print("PASS meet relaxation, raised again, story checks, enemies, combat and unrelated states")
