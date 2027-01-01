"""Run with python hud_review.py /path/to/gamedata and luajit on PATH."""
from pathlib import Path
from math import radians, sin, cos
import re
import subprocess
import sys
from xml.etree import ElementTree as ET

root = Path(sys.argv[1])
configs = root / "configs"
def script(name):
    return (root / "scripts" / (name + ".script")).read_text(encoding="cp1251")

main, select = script("ui_main_menu"), script("ui_mm_faction_select")
for suffix in ("", "_16"):
    xml = ET.fromstring((configs / "ui" / ("ui_mm_main" + suffix + ".xml")).read_text(encoding="cp1251"))
    buttons = [node.attrib["name"] for node in xml.iter("btn") if node.get("caption") == "ui_mm_newgame"]
    assert buttons == ["btn_iwp_character"] * 3, buttons
options = script("ui_mm_opt_gameplay")
assert "ads_hud_fov" not in options
for lang in ("eng", "rus"):
    xml = ET.parse(configs / "text" / lang / "ui_st_ixray.xml")
    for key in ("fov", "hud_fov", "ads_fov"):
        entry = xml.findall(f"string[@id='iwp_opt_{key}']/text")
        assert len(entry) == 1 and entry[0].text.strip(), key
        assert options.count(f'"iwp_opt_{key}", "{key}"') == 1
settings = (configs / "mod_system_ixray.ltx").read_text(encoding="latin1")
base = re.split(r"^!?\[",settings.split("![hud_base]",1)[1],flags=re.M)[0]
fields = dict(re.findall(r"(?m)^(\w+)[ \t]*=[ \t]*([^;\n]+)",base))
assert fields["configurable_aim_fov"].strip() == fields["disable_bore"].strip() == "true"
assert float(fields["hud_viewport_near"]) == .01
for aim in ("", "aim_"):
    for suffix in ("","_16x9"):
        def offset(event):
            def vec(typ):
                return tuple(map(float, fields[f"hud_{aim}move_{event}_offset_{typ}{suffix}"].split(",")))
            return vec("pos"),vec("rot")
        for event in ("jump", "fall", "landing", "landing2"):
            # The base section supplies IWP air offsets for both aspect ratios.
            for kind in ("pos", "rot"):
                assert f"hud_{aim}move_{event}_offset_{kind}{suffix}" not in fields
        pitch = float(fields["safemode_hud_offset_rot"+suffix].split(",")[0])
        y = float(fields["safemode_hud_offset_pos"+suffix].split(",")[1])
        assert -.10 < y - .4 * sin(pitch) < -.05
        assert float(fields["safemode_hud_offset_rot"+suffix].split(",")[1]) < 0
        if aim:
            for direction in ("llookout", "rlookout"):
                for motion in ("", "to_", "from_"):
                    assert offset(motion + direction) == ((0, 0, 0), (0, 0, 0))
        else:
            assert offset("llookout") == ((-.05, -.03, 0), (0, 0, -7))
            assert offset("rlookout") == ((.03, -.01, 0), (0, 0, 8.5))
            assert offset("left") == ((-.02, -.014, 0), (0, 0, -3.5))
            assert offset("right") == ((.03, -.007, 0), (0, 0, 5))
            # Collision uses rotateX in radians, unlike HPB motion in degrees.
            x, y, z = map(float, fields["collision_hud_offset_pos" + suffix].split(","))
            pitch, yaw, bank = map(float, fields["collision_hud_offset_rot" + suffix].split(","))
            assert yaw == bank == 0 and abs(pitch + radians(10)) < 1e-7
            assert (x, y, z) == (.01, -.035, 0)
            assert .034 < y - .4 * sin(pitch) < .035
assert fields["iwp_hud_motion"].strip() == "true"
assert 0 < float(fields["collision_dist_min"]) < float(fields["collision_dist_max"])
assert float(fields["collision_damping"]) ** 2 > 4 * float(fields["collision_stifness"])
assert tuple(float(fields["inertion_pitch_offset_" + key]) for key in "rnd") == (.001, .006, .005)
print("PASS HIP/ADS axes and 4:3/16:9 menu buttons, both languages and all FOV controls", flush=True)

def method(text, name):
    return re.search(r"^function " + re.escape(name) + r"\s*\(.*?^end\b",text,re.S|re.M).group(0)

callback = re.search(r'self:AddCallback\("btn_iwp_character".*', main).group(0)
difficulty = re.search(r'self\.table_difficulty\s*=\s*\{[^}]+\}',select).group(0)
src = """
local SKIP_FACTION_SELECTION = false
local faction_ui
main_menu, ui_events = {}, {BUTTON_CLICKED=102}
local dialog = {}
local C = dialog
"""
src += method(main, "main_menu:OnIwpCharacter") + "\n" + method(main,"main_menu:ShowFactionUI") + "\n"
src += "do local faction_ui=C\n"
for methodname in ("LoadDifficulty","OnSelectDifficulty","OnStartGame"):
    src += method(select,"faction_ui:" + methodname) + "\n"
src += "end\n"
src += """
local self = main_menu
local click
function self:AddCallback(btn, event, fn, obj)
    assert(btn=="btn_iwp_character" and event==102 and obj==self)
    click = fn
end
""" + callback + """
local shows, creates=0, 0
function main_menu:HideDialog() end
function main_menu:Show(v) assert(not v) end
function dialog:ShowDialog(v) assert(v) shows = shows+1 end
ui_mm_faction_select={faction_ui=function(owner)
    creates=creates+1
    dialog.owner = owner
    return dialog
end}
local self = dialog
""" + difficulty + """
function gs(s) return s end
dialog.list_difficulty = {
    ClearList=function(t) t.items = {} t.id = 0 end,
    SetText=function(t,s) t.text = s end,
    AddItem=function(t,s,i) t.items[i]=s end,
    CurrentID=function(t) return t.id end
}
dialog:LoadDifficulty()
assert(dialog.selected_difficulty == "gd_master")
dialog.character_name={GetText=function()return "IWP" end}
dialog.selected_map="esc"
function location(s) if s == "esc" then return {true,123,"spot"} end end
dialog.access=true
dialog.selected_hardcore_regen={}
dialog.selected_timer={}
dialog.list_inv={GetSize=function()return 0 end}
local written,executed,started
axr_main={config={w_value=function(t,section,k,v)
    if k=="new_game_difficulty" then written=v end
end,save=function() end}}
function set_start_position_from_smart()end
function set_start_game_vertex_id(id)assert(id==123)end
function set_start_position(v)assert(v=="spot")end
function get_console()return {execute=function(t,cmd) executed=cmd end}end
function main_menu:StartGame() assert(executed=="g_game_difficulty "..written) started=true end
for i,token in ipairs({"gd_novice","gd_stalker","gd_veteran","gd_master"}) do
    written,executed,started=nil,nil,false
    click(main_menu)
    assert(shows==i and creates==1 and not started and not executed)
    assert(dialog.list_difficulty.items[i]==token)
    dialog.list_difficulty.id=i
    dialog:OnSelectDifficulty()
    assert(dialog.selected_difficulty==token)
    dialog:OnStartGame()
    assert(started and written==token)
end
print("PASS direct new game, cached dialog and four difficulty selections at startup")
"""
subprocess.run(["luajit","-"],input=src.encode("cp1251"),check=True)
