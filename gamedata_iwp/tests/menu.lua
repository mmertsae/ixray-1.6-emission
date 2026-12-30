-- Drive the shipped IWP menu, including list selection, with simulated UI widgets.
local fixture=dofile(arg[2])
local function ini(t)
 local f={}
 local keys={}
 for k,v in pairs(t) do
  local ids={}
  for name in pairs(v) do ids[#ids+1]=name end
  table.sort(ids)
  keys[k]=ids
 end
 function f:line_count(k) return #assert(keys[k],k) end
 function f:r_line(k,i) local id=assert(keys[k][i+1]) return true,id,t[k][id] end
 function f:section_exist(k) return t[k]~=nil end
 function f:r_string_ex(k,n) return t[k] and t[k][n] end
 function f:r_float_ex(k,n) return tonumber(self:r_string_ex(k,n)) end
 return f
end
local files={player_icons='icons',new_game_loadouts='items',new_game_options='options',new_game_start_locations='maps'}
function ini_file(p)
 if p:find("task_manager") then return ini({}) end
 return ini(fixture[assert(files[p:match("(%w[%w_]+)%.ltx")],p)])
end
function system_ini() return ini(fixture.sys) end
local function no()end
function device() return {width=1920,height=1080} end
game={translate_string=function(s) return assert(s) end}
alun_utils={str_explode=function(s) local t={} for v in s:gmatch("[^,]+") do t[#t+1]=v:match("^%s*(.-)%s*$") end return t end, read_from_ini=function(s,k,n)return s:r_string_ex(k,n)end}
local callbacks={}
function RegisterScriptCallback(k,f)callbacks[k]=assert(f) end
local widget={}
local function new(base) return setmetatable({rows={},check=false},{__index=base or widget}) end
for s in ("Enable SetAutoDelete SetWndRect SetWndSize SetWndPos Show ShowSelectedItem SetStretchTexture AdjustHeightToText SetFont SetTextColor SetTextureRect SetEllipsis AddWindow AddItem ClearList Clear ParseFile"):gmatch("%w+") do widget[s]=no end
for s in ("Init3tButton InitCheck InitListBox InitComboBox InitEditBox InitTextWnd InitStatic InitScrollView GetTextItem"):gmatch("%w+") do widget[s]=function() return new() end end
function widget:Register(obj,id) assert(obj and id) end
function widget:AddCallback(n,k,f) assert(f,n) end
function widget:SetText(s) self.text=assert(s) end
function widget:GetText() return self.text end
function widget:GetWndPos() return {x=5,y=5} end
function widget:GetWidth() return 90 end
function widget:GetHeight() return 48 end
function widget:GetSize() return #self.rows end
function widget:InitTexture(t) assert(t) end
function widget:GetItemByIndex(i) return assert(self.rows[i+1]) end
function widget:RemoveItem(obj)
 for i,v in ipairs(self.rows) do if obj==v then table.remove(self.rows,i) self.selection=nil return end end
 error('stale list entry')
end
function widget:RemoveAll() self.rows={} self.selection=nil end
function widget:GetSelectedItem() return self.selection end
function widget:AddExistingItem(obj) self.rows[#self.rows+1]=obj end
function widget:GetCheck()return self.check end
function widget:SetCheck(v)self.check=v end
function widget:CurrentID()return self.selected or -1 end
function widget:set(x,y,z) self.x,self.y,self.z=x,y,z return self end
function CScriptXmlInit()return new()end
function vector()return new()end
vector2=vector Frect=vector
function class(name) return function(base)
 local t=setmetatable({},{__index=widget,__call=function(self,...) local o=new(self) o:__init(...) return o end})
 _G[name]=t
end end
super=no GetARGB=no GetFontLetterica16Russian=no
ui_events={} relation_registry={community_relation=function()return 0 end}
local state,cache,reg,now={}, {}, {}, 0
local config={r_value=function(_,s,k)return cache[k]end,w_value=function(_,s,k,v)cache[k]=v end,save=no}
axr_main={config=config}
utils={round=math.floor} USE_MARSHAL=true
function set_start_position_from_smart(s)assert(s=="")end
local pos,vertex,starts,items
function set_start_game_vertex_id(v) vertex=v end
function set_start_position(p)pos=p end
local function command(self,s)self.command=s end
local con={execute=command}
function get_console()return con end
function time_global()return now end
function GetRegistryValue(_,k,d)return reg[k] or d end
function SetRegistryValue(_,k,v)reg[k]=v end
alife_storage_manager={get_state=function()return state end}
ironman_manager={start_campaign=no}
game_relations={set_community_goodwill_for_faction=no,change_factions_community_num=no}
function character_community()return db.actor.comm end
function IsSurvivalMode()return state.enable_survival_mode end
function IsWeapon(_,s)return fixture.sys[s].ammo_class~=nil end
function IsOutfit()return false end
IsHeadgear=IsOutfit clsid={}
function set_condition_by_id(_,v) assert(v>=.7 and v<=1) end
local actor={position=vector,level_vertex_id=no,game_vertex_id=no,money=function()return 0 end,give_money=function(_,v)assert(v>0)end,alive=function()return true end,
 set_character_name=function(self,v)self.name=v end,set_character_community=function(self,v)self.comm=v end,set_profile_name=function(self,v)assert(v==self.comm)end}
db={actor=actor,actor_binder={}}
local sim={actor=function()return actor end,create=function(_,s)assert(fixture.sys[s],s) items[#items+1]=s return {clsid=function()return s end} end}
function alife()return sim end
give_info=no
function has_alife_info()return false end
task_manager={get_task_manager=function()return {give_task=no}end}
function random_choice(x)return x end
strformat=string.format
SetHudMsg=no printf=no
dofile(arg[1]..'/scripts/ui_mm_faction_select.script')
on_game_start()
starts=0
local ui=faction_ui({StartGame=function()starts=starts+1 end})
local tested=0
for _,fac in ipairs({'army','stalker','csky','monolith','freedom','bandit','dolg','killer','ecolog','zombied'}) do
 ui:PopupFaction_Show(true)
 ui:OnFactionSelect(fac)
 ui:PopupIcon_Show(true)
 ui:OnIconSelect(#ui.table_icon)
 assert(ui.selected_faction==fac and #ui.table_icon>1 and #ui.table_icon<=30)
 local inv,lo=ui.list_inv,ui.list_loadout
 local n,l=inv:GetSize(),lo:GetSize()
 assert(n>=4 and l>0)
 inv.selection=inv.rows[1] ui:OnInventoryDbClicked() assert(n==inv:GetSize())
 lo.selection=lo.rows[1] ui:OnLoadoutClicked() ui:OnLoadoutDbClicked()
 assert(n+1==inv:GetSize() and ui.points_used>0)
 inv.selection=inv.rows[#inv.rows] ui:OnInventoryClicked() ui:OnInventoryDbClicked()
 assert(ui.points_used==0 and ui.points_left==1000 and n==inv:GetSize() and l==lo:GetSize())
 for i=1,20 do
  ui:LoadLoadout(true)
  assert(ui.points_left>=0 and ui.points_used+ui.points_left==1000 and n+l==inv:GetSize()+lo:GetSize())
 end
 for i,name in ipairs(ui.table_map) do
  if name~='random_location' then
   state,items={},{}
   ui.list_map.selected=i ui:OnSelectMap()
   ui.character_name:SetText("Ivan Petrov")
   ui:OnStartGame()
   local loc=fixture.maps[name]
   assert(vertex==tonumber(loc.gvid) and pos.x==tonumber(loc.x) and pos.y==tonumber(loc.y) and pos.z==tonumber(loc.z))
   assert(cache.new_game_map==name and cache.new_game_faction==fac)
   callbacks.on_game_load()
   assert(db.actor.comm=='actor_'..fac and db.actor.name=='Ivan Petrov')
   assert(db.actor_binder.character_icon==ui.selected_icon and #items>=inv:GetSize())
   local count=#items
   callbacks.actor_on_first_update() callbacks.on_game_load() callbacks.actor_on_first_update()
   assert(not cache.new_game_map and not cache.new_game_loadout and #items==count)
   tested=tested+1
  end
 end
end
assert(tested==34 and starts==tested)
ui:OnRandomize()
ui:OnFactionSelect('stalker')
ui.ck_story:SetCheck(true) ui:OnCheckSetStory() assert(#ui.table_map==1 and ui.selected_map=="rookie_village")
ui.ck_azazel_mode:SetCheck(true) ui:OnCheckSetAzazel() assert(not ui.ck_story:GetCheck())
ui.ck_survival:SetCheck(true) ui:OnCheckSetSurvival()
ui.ck_hardcore:SetCheck(true) ui.ck_campfire:SetCheck(true) ui.ck_conditions:SetCheck(true)
ui.selected_timer=ui.table_timer[2] ui.selected_hardcore_regen=ui.table_hardcore_regen[2]
ui:OnStartGame() assert(cache.new_game_map~='random_location')
callbacks.on_game_load()
assert(state.enable_survival_mode and state.enable_azazel_mode and state.enable_campfire_mode and state.enable_conditions_mode)
assert(state.uuid and state.death_limit==1 and state.ironman_life_cycle==48 and state.enable_timer_mode==10)
callbacks.actor_on_first_update()
local uuid=state.uuid
record_death() record_death() assert(state.death_count==1)
state={uuid=uuid,death_limit=1}
callbacks.actor_on_first_update()
assert(con.command=="disconnect" and state.death_count==1)
state={enable_timer_mode=10,enable_campfire_mode=true}
callbacks.actor_on_first_update()
level={name=function()return "l01_escape" end}
bind_campfire={campfires_all={}}
assert(not allow_save())
level.name=function()return 'labx8' end
assert(allow_save()) callbacks.save_file_created() assert(not allow_save())
now=600000 assert(allow_save())
print("PASS 34 faction starts, 10 portrait lists, 200 random kits, budget, story filter, single supply grant, modes, lives and timer")
