-- Run the shipped Lua code with the game's real time queue and mock engine objects.
local roots={arg[1],arg[2]}
local function file(name,old)
 for i=old and 2 or 1,2 do
  local f=io.open(roots[i]..'/scripts/'..name..'.script','rb')
  if f then local data=f:read('*a');f:close();return (data:gsub('\r','')) end
 end
 error(name)
end
local function run(src,tag,env)
 local f=assert(loadstring(src,'@'..tag))
 if env then setfenv(f,env)end
 f()
end
local function part(name,from,to,env,old)
 local src=file(name,old)
 local l=assert(src:find(from,1,true),from)
 run(src:sub(l,assert(src:find(to,l+1,true),to)-1),name,env)
end
local paths,sec,ini={},nil,{}
local f=io.open(roots[2]..'/configs/sr_teleport_sections.ltx')
for line in f:lines()do
 line=line:match('^([^;]*)')
 local n=line:match('^%s*%[([%w_]+)%]')
 if n then sec={};paths[n]=sec end
 local k,v=line:match('^%s*([%w_]+)%s*=%s*([^%s]+)')
 if k then sec[k]=v end
end
f:close()
function ini:r_string_ex(n,k)return paths[n][k] end
function ini:r_bool_ex(n,k,d)if paths[n][k] then return paths[n][k]=='true' end return d end
ini_file=function()return ini end
local now=1000
time_global=function()return now end
local function tick(delta)now=now+delta;ProcessEventQueue(false)end
local function nop()end
local function yes()return true end
local function no()return false end
local events={}
function RegisterScriptCallback(n,fn)events[n]=events[n] or {};table.insert(events[n],fn)end
function SendScriptCallback(n,...)for _,f in ipairs(events[n] or {})do f(...)end end
local moved,elapsed,weather,indicators,input,fx,car,errors,broken,force_fail=0,0,0,true,true,false,nil,{},false,false
local cons={snd_volume_music=.38,snd_volume_eff=.73}
function cons:get_float(n)return self[n] end
function cons:execute(s)local k,v=s:match('^(%S+) (.+)$');self[k]=tonumber(v) end
get_console=function()return cons end
level={name=function()return 'source' end,disable_input=function()input=false end,enable_input=function()input=true end,
 is_ui_shown=function()return indicators end,indicators_shown=no,hide_indicators_safe=function()indicators=false end,show_indicators=function()indicators=true end,
 add_pp_effector=function(_,k)assert(k==1313);fx=true end,remove_pp_effector=function(k)assert(k==1313);fx=false end,
 patrol_path_exists=function(n)return not broken and n and #n>0 end,
 change_game_time=function(_,h,m)assert(h>=0 and m>=0);elapsed=elapsed+1 end}
local function move(_,pos)assert(pos.x==4);if force_fail then error('simulated movement error')end;moved=moved+1 end
db={actor={is_talking=no,get_attached_vehicle=function()return car end,set_actor_position=move,set_actor_direction=nop,detach_vehicle=function()car=nil end}}
get_hud=nop
printf=function(fmt,...)errors[#errors+1]=string.format(fmt,...)end
function vector()return {set=function(self,x,y,z)if type(x)=='table' then return self:set(x.x,x.y,x.z)end;self.x,self.y,self.z=x,y,z;return self end}end
function patrol(n)return {count=function()return 1 end,point=function()return vector():set(4,2,3) end,level_vertex_id=function()return 5 end,game_vertex_id=function()return 8 end}end
device=function()return {cam_dir={getH=function()return .1 end}}end
alun_utils={str_explode=function(raw)local v={};for n in raw:gmatch('[^,]+')do v[#v+1]=n end return v end}
surge_manager={get_surge_manager=function()return {}end}
psi_storm_manager={get_psi_storm_manager=function()return {}end}
level_weathers={get_weather_manager=function()return {forced_weather_change=function()weather=weather+1 end}end}
game_graph=function()return {valid_vertex_id=no}end
bind_container={containers={}}
TeleportObject=nop
xr_effects=setmetatable({},{__index=_G})
part('xr_effects','function disable_ui_change_level','function disable_anabiotic',xr_effects)
part('_g','local ev_queue = {}','function ProcessEventQueueState')
part('___ixr_engine_callbacks','function CALifeUpdateManager__on_before_change_level','function CUIActorMenu_CanMoveToPartner')
local function ui(old)
 local src=file('ui_sr_teleport',old)
 local mod=setmetatable({msg_box_ui={}},{__index=_G})
 local body=src:sub(assert(src:find(old and 'function msg_box_ui:OnMsgOk()' or '-- The drop point',1,true)),assert(src:find('function msg_box_ui:InitControls()',1,true))-1)
 run('local ini=ini_file("sr_teleport_sections.ltx")\n'..body,'ui_sr_teleport',mod)
 return mod
end
local source='aes_space_restrictor_to_pripyat'
part('_g','function _G_on_before_level_changing','function run_dynamic_element',nil,true)
RegisterScriptCallback('on_before_level_changing',_G_on_before_level_changing)
local ok,err=pcall(ui(true).msg_box_ui.OnMsgOk,{name=source})
assert(not ok and err:find('packet') and not input and not indicators and cons.snd_volume_eff==0,tostring(err))
tick(9000);assert(moved==0)
print('PASS reproduced missing packet and locked controls before the fix')
input,indicators,fx,cons.snd_volume_music,cons.snd_volume_eff=true,true,false,.38,.73
events={}
part('_g','function _G_on_before_level_changing','function run_dynamic_element')
RegisterScriptCallback('on_before_level_changing',_G_on_before_level_changing)
local u=ui(false);u.on_game_start()
local function packet(offset,size)
 local p={idx=offset}
 function p:r_tell()return self.idx end
 function p:r_seek(n)self.idx=n end
 function p:r_elapsed()return size+offset-self.idx end
 function p:r_u16()assert(self.idx==offset);self.idx=self.idx+2;return 42 end
 function p:r_u32()self.idx=self.idx+4;return 11 end
 function p:r_vec3(v)v:set(4,2,3);self.idx=self.idx+12 end
 return p
end
local function send(offset)
 local p=packet(offset,30)
 CALifeUpdateManager__on_before_change_level(p)
 assert(p:r_tell()==offset)
end
local function fresh()
 SendScriptCallback('actor_on_net_destroy')
 SendScriptCallback('on_game_load')
 moved,elapsed,weather,input,indicators,fx,car,errors=0,0,0,true,true,false,nil,{}
 cons.snd_volume_music,cons.snd_volume_eff=.38,.73
end
local function restored()
 assert(input and indicators and not fx and cons.snd_volume_music==.38 and cons.snd_volume_eff==.73)
end
local function start(n,auto)u.msg_box_ui.OnMsgOk({name=n or source,disable_msg=auto})end
local normal,local_count=0,0
for n,fields in pairs(paths)do
 fresh();start(n);start(n)
 assert(not input and not indicators and fx and moved==0,n)
 tick(1999);assert(moved==0)
 tick(1);assert(moved==1,n)
 if n:find('^mar_teleport_')then
  local_count=local_count+1
  restored()
 else
  normal=normal+1
  assert(elapsed==0)
  SendScriptCallback('on_before_level_changing')
  CALifeUpdateManager__on_before_change_level(packet(2,18))
  assert(elapsed==0)
  send(2);send(7)
  assert(not input and not indicators)
 end
 assert(elapsed==1 and weather==1 and #errors==0,n)
 tick(6000);assert(elapsed==1 and #errors==0)
 fresh();u.msg_box_ui.OnMsgCancel({name=n});tick(9000);restored()
 assert(elapsed==0 and moved==(fields.reject_path and 1 or 0),n)
end
assert(normal==96 and local_count==3)
print('PASS configured paths',normal,'with simulated engine packets,',local_count,'local, 99 cancel paths, no duplicate moves or time charges')
fresh();start();tick(2000);tick(4999);assert(not input);tick(1);restored();assert(elapsed==0 and #errors==1);start();tick(2000);send(2);assert(elapsed==1)
fresh();broken=true;start();broken=false;restored();assert(moved==0)
fresh();start();SendScriptCallback('actor_on_net_destroy');tick(10000);assert(moved==0)
fresh();force_fail=true;start();tick(2000);force_fail=false;restored();assert(#errors==1)
fresh();indicators=false;start();tick(2000);tick(5000);assert(input and not indicators)
fresh();start(nil,true);tick(2000);restored();send(2);assert(elapsed==1)
fresh();car={force_set_position=move,id=function()return 5 end};start();tick(2000);send(2);assert(moved==1 and elapsed==1)
fresh();paths.extra={position='4,2,3,0.4',allow_vehicle='false',reject_path='test'}
car={force_set_position=move,id=function()return 5 end};start('extra');tick(2000);send(2);assert(moved==1 and not car and elapsed==1)
print('PASS timeout recovery, retry, invalid path, teardown, movement error, hidden HUD, automatic transfer, vehicle modes, packet offsets')
