"""Validate the actual item detail and comparison branches with lightweight UI doubles."""
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import xml.etree.ElementTree as ET

root = Path(sys.argv[1] if len(sys.argv)>1 else ".")
ui = root / "src/xrGame/ui"
cfg = (Path(sys.argv[2]) if len(sys.argv)>2 else root / "gamedata") / "configs"
for variant in ["", "_16"]:
    doc = ET.fromstring((cfg / "ui" / ("actor_menu_item"+variant+".xml")).read_text("cp1251"))
    panel = doc.find("wpn_params")
    assert doc.find("descr_list/font") is not None
    for field in ["accuracy", "handling", "damage", "rpm"]:
        key = "cap_" + field + "_inc"
        assert len(panel.findall(key)) == 1
        label, bar = panel.find(key), panel.find("progress_" + field)
        assert label.get("y") == panel.find("cap_" + field).get("y")
        assert int(label.get("x")) >= int(bar.get("x")) + int(bar.get("width"))
        assert int(label.get("x")) + int(label.get("width")) <= int(panel.get("width"))
        assert label.find("text").get("align") == "r"

data = (cfg / "weapons/weapons_scopes.ltx").read_text("latin1")
marked = {name for name, block in re.findall(r"^\[([^]]+)\]([^\[]+)", data, re.M)
          if re.search(r"^collimator\s*=\s*true\s*$", block, re.M)}
assert marked == {"ac10632", "ekp", "eot", "microt1", "okp", "rakurs"}, marked

item = (ui/"UIItemInfo.cpp").read_text("latin1")
rows = item[item.index("if (IsGameTypeSingle() && m_desc_info.pDescFont)"):item.index("if(m_desc_info.bShowDescrText)")]
keys = set(re.findall(r'"((?:st_|ui_)[a-z0-9_]+)"',rows))
assert len(keys) == 13
for lang in ("rus", "eng"):
    strings = "".join(p.read_text("latin1") for p in (cfg / "text" / lang).rglob("*.xml"))
    for key in keys:
        assert re.search(r'<string id="'+key+r'">\s*<text>[^<]+</text>', strings), (lang,key)
print("PASS both XML layouts, four label bounds per layout, 13 localized fields in rus/eng and six 1x sights", flush=True)

wpn = (ui/"UIWpnParams.cpp").read_text("latin1")
delta = wpn[wpn.index("const float Delta[]"):wpn.index("if (IsGameTypeSingle())",wpn.index("const float Delta[]"))]
code = r"""
#include <algorithm>
#include <cassert>
#include <cmath>
#include <cstdio>
#include <memory>
#include <string>
#include <vector>
using shared_str=std::string;
using string512=char[512];
using string256=char[256];
using string64=char[64];
#define xr_sprintf(dst,...) std::snprintf(dst,sizeof(dst),__VA_ARGS__)
int color_rgba(int r,int g,int,int){return g-r;}
bool _valid(float x){return std::isfinite(x);}
bool fis_zero(float v){return std::abs(v)<1.e-6f;}
bool single=true;
bool IsGameTypeSingle(){return single;}
struct Strings {shared_str translate(const char* key){return key;}} strings,*g_pStringTable=&strings;
struct CUIStatic {
    std::string text;
    bool visible=false;
    int color=0;
    void SetTextColor(int value){color=value;}
    void SetText(const char* value){text=value;}
    void Show(bool b){visible=b;}
    void SetWidth(int w){assert(w>0);}
    void SetTextComplexMode(bool b){assert(b);}
    void SetFont(bool f){assert(f);}
    void AdjustHeightToText(){assert(!text.empty());}
};
struct CArmorBase {
    float m_fHealthRestoreSpeed=0;
    shared_str nv;
    shared_str GetNV_Sect(){return nv;}
};
struct CCustomOutfit : CArmorBase {
    float m_additional_weight=0;
    unsigned get_artefact_count(){return 3;}
};
struct Weapon {float speed=711.f;float getStartBulletSpeed(){return speed;}};
struct Item {
    float condition=.836f;
    bool uses=true;
    Weapon* weapon=nullptr;
    CCustomOutfit* outfit=nullptr;
    CArmorBase* armor=nullptr;
    bool IsUsingCondition(){return uses;}
    float GetConditionToShow(){return condition;}
    Weapon* cast_weapon(){return weapon;}
    CCustomOutfit* cast_outfit(){return outfit;}
    CArmorBase* cast_armorbase(){return armor;}
};
struct Scroll {
    std::vector<std::unique_ptr<CUIStatic>> rows;
    void AddWindow(CUIStatic* row,bool owned){assert(owned);rows.emplace_back(row);}
    int GetDesiredChildWidth(){return 280;}
};
struct Params {bool Check(Item& item){return item.weapon!=nullptr;}};
struct Info {
    struct {bool pDescFont=true;} m_desc_info;
    Params params,*UIWpnParams=&params;
    Scroll scroll,*UIDesc=&scroll;
    void hover(Item* pInvItem){
        scroll.rows.clear();
"""
code += rows + r"""
    }
};
CUIStatic labels[4];
void compare(Item* slot_wpn,Item& cur_wpn){
    auto slot_weapon=slot_wpn?slot_wpn->weapon:nullptr;
    CUIStatic* m_Comparison[]={labels,labels+1,labels+2,labels+3};
    float cur_accur=50,slot_accur=39,cur_hand=20,slot_hand=24.5f;
    float cur_damage=40,slot_damage=40,cur_rpm=30,slot_rpm=29.99f;
"""
code += delta + r"""
}
int main(){
    Info ui;
    auto& rows=ui.scroll.rows;
    Item item,other;
    Weapon gun;
    CCustomOutfit suit;
    item.weapon=&gun;
    ui.hover(&item);
    assert(rows.size()==2 && rows[0]->text=="st_condition  83.6%" && rows[1]->text=="ui_bullet_speed  711 st_bullet_speed");
    item.condition=1.5f;
    ui.hover(&item);
    assert(rows[0]->text=="st_condition  100.0%");
    item.condition=-.5f;
    ui.hover(&item);
    assert(rows[0]->text=="st_condition  0.0%");
    item.condition=NAN;gun.speed=NAN;
    ui.hover(&item);
    assert(rows.empty());
    other.weapon=&gun;
    compare(&other,item);
    assert(labels[0].visible && labels[0].text=="+11.0" && labels[0].color>0);
    assert(labels[1].visible && labels[1].text=="-4.5" && labels[1].color<0);
    assert(!labels[2].visible && !labels[3].visible);
    compare(nullptr,item);
    for(auto& label:labels)assert(!label.visible);
    compare(&item,item);
    for(auto& label:labels)assert(!label.visible);
    item.weapon=nullptr;item.uses=false;
    ui.hover(&item);
    assert(rows.empty());
    item.armor=item.outfit=&suit;
    suit.nv="effector_nightvision_2";
    suit.m_additional_weight=12.f;
    suit.m_fHealthRestoreSpeed=.001f;
    ui.hover(&item);
    assert(rows.size()==4 && rows[0]->text=="st_max_artefact  3 st_pcs");
    assert(rows[1]->text=="ui_inv_outfit_additional_weight  +12.0 st_kg");
    assert(rows[2]->text=="st_nightvision  st_nightvision_2" && rows[3]->text=="st_max_restore_health  +6.60%");
    item.outfit=nullptr;suit.nv="";suit.m_fHealthRestoreSpeed=0;
    ui.hover(&item);
    assert(rows.size()==1 && rows[0]->text=="st_nightvision  st_nightvision_none");
    single=false;ui.hover(&item);assert(rows.empty());
    puts("PASS condition bounds and exclusion, bullet speed, comparison reset, armor, helmet and invalid values");
}
"""
with tempfile.TemporaryDirectory() as folder:
    file = Path(folder) / "item_info.cpp"
    file.write_bytes(code.encode("latin1"))
    subprocess.run(["g++", "-std=c++17", "-no-pie", "-fsanitize=address,undefined", str(file), "-o", str(file.with_suffix(""))], check=True)
    subprocess.run([str(file.with_suffix(""))], check=True)
