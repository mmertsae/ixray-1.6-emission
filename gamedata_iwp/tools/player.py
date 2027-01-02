"""Rebuild the complete 2703 player overlay from P01 and flat Release binaries."""
from pathlib import Path
import argparse
import hashlib
import re
import shutil
import subprocess
import sys
import tempfile
from developer import check_input_abi, inspect_pe, require, HASHLINE

HERE = Path(__file__).resolve().parents[1]


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def package(base, release, output):
    require(not output.exists(), "Choose a new directory")
    require(not any(output.is_relative_to(p) for p in (base, release)), "Use a separate output path")
    require(sha(base / ".xrignore") == "469b16401215f13d834f5758d80aeaad73a07d658371425b658ae3772e6373bd", "Use clean P01")
    with tempfile.TemporaryDirectory() as tmp:
        stage = Path(tmp) / "player"
        subprocess.run([sys.executable, HERE / "apply.py", base, stage], check=True)
        git = ["git", "-c", "core.autocrlf=false", "-c", "core.whitespace=cr-at-eol"]
        subprocess.run(git + ["init", "-q"], cwd=stage, check=True)
        for name, patch in [(".xrignore", "IWP_files"), ("Start_IWP.cmd", "Start_IWP")]:
            shutil.copyfile(base / name, stage / name)
            subprocess.run(git + ["apply", "--whitespace=nowarn", str(HERE / "patches" / (patch + ".patch"))], cwd=stage, check=True)
        require(sha(stage / ".xrignore") == "3df07df9689d646eddaec7f9015539e6dfe3b828103decabac083fce2a5d849d", "Unexpected scan rules")
        (stage / "bin").mkdir()
        names = {p.name for p in (base / "bin").iterdir() if p.is_file()}
        require(len(names) == 38 and "xrGame.dll" in names and "alsoft.ini" in names, "Wrong P01 runtime")
        for name in names:
            binary = release / name
            if name != "alsoft.ini":
                inspect_pe(binary)
            shutil.copyfile(binary, stage / "bin" / name)
        check_input_abi(stage / "bin")
        game = (stage / "bin" / "xrGame.dll").read_bytes()
        require(b"count##IT_InGameSpawnManager" not in game and b"anm_bolt_end" in game and b"iwp_knife_chain" in game and b"iwp_detector_release" in game and b"g_breath_toggle" in game and b"g_sprint_toggle" in game and b"iwp_shot_direction" in game and b"Improved Weapon Pack - EMISSION" in game, "Expected 2703 Release")
        cmd = stage / "Start_IWP.cmd"
        pattern = re.compile(HASHLINE.pattern.replace("bin_dev", "bin"))
        text, n = pattern.subn(lambda m: m[1] + sha(stage / "bin" / m[2]) + m[4], cmd.read_text(encoding="ascii").replace("migrate_2601_keys", "migrate_2602_keys").replace("2601", "2703"))
        require(n == 6 and text.count("-hashfile ") == n, "Launcher format mismatch")
        checks = [
            ("iwp_knife_chain", r"configs\mod_system_iwp_weapons.ltx"),
            ("iwp_shell_visual_delay_ms", r"configs\mod_system_iwp_weapons.ltx"),
            ("iwp_pointer", r"configs\ui\backend\cursor.xml"),
            ("iwp_emission", r"configs\ui\ui_mm_main_16.xml"),
            ("val_speed", r"configs\ui\actor_menu_item_16.xml"),
            ("indicator_sleepiness", r"configs\ui\maingame_16.xml"),
            ("migrate_2701_keys", r"scripts\bind_stalker_ext.script"),
            ("actor_weapon_raised", r"scripts\xr_conditions.script"),
            ("relax_if_lowered", r"scripts\xr_meet.script"),
            ("actor_weapon_raised", r"scripts\gulag_general.script"),
            ("g_sprint_toggle", r"scripts\ui_mm_opt_gameplay.script"),
            ("bind wpn_zoom_alter kC", r"configs\ixray_settings\default_controls.ltx"),
            ("iwp_shot_direction", r"configs\mod_system_iwp_weapons.ltx"),
            ("collimator = true", r"configs\weapons\weapons_scopes.ltx"),
            ("cap_accuracy_inc", r"configs\ui\actor_menu_item.xml"),
            ("cap_accuracy_inc", r"configs\ui\actor_menu_item_16.xml"),
            ("nv_tunnel", r"configs\ui\ui_custom_msgs_16.xml"),
            ("bind breath_hold kLMENU", r"configs\ixray_settings\default_controls.ltx"),
            ("allow_safemode = true", r"configs\mod_system_ixray.ltx"),
            ("iwp_reticle_uv", r"shaders\d3d11\iwp_reticle.hlsli"),
            ("iwp_reticle_uv", r"shaders\d3d11\iwp_collimsight.ps.hlsl"),
        ]
        extra = "".join(f'findstr /i /l /c:"{word}" "gamedata\\{name}" >nul || goto :incompletepatch\n' for word, name in checks)
        for texture in ("iwp_pointer.dds", "iwp_emission.dds"):
            extra += f'if not exist "gamedata\\textures\\ui\\{texture}" goto :incompletepatch\n'
        anchor = 'findstr /i /l /c:"migrate_2602_keys"'
        require(text.count(anchor) == 1, "Missing control migration check")
        text = text.replace(anchor, extra + anchor)
        cmd.write_bytes(text.replace("\n", "\r\n").encode("ascii"))
        shutil.copyfile(HERE.parent / "IWP_PORT.md", stage / "IWP_PORT.md")
        shutil.copyfile(HERE / "patches" / "P01c_default.patch", stage / "P01c_default.patch")
        # Keep hashes of unchanged base files for a full post-installation check.
        sums = {name: value for value, name in (s.split("  ", 1) for s in (base / "SHA256SUMS.txt").read_text(encoding="utf-8").splitlines())}
        # Some P01 staging manifests already list the 2601 notes.
        sums.pop("CHANGELOG_2601.md", None)
        for p in stage.rglob("*"):
            if p.is_file() and ".git" not in p.relative_to(stage).parts:
                sums[p.relative_to(stage).as_posix()] = sha(p)
        (stage / "SHA256SUMS.txt").write_bytes("".join(value + "  " + name + "\r\n" for name, value in sorted(sums.items())).encode("utf-8"))
        shutil.copytree(stage, output, ignore=shutil.ignore_patterns(".git"))
        print(f"Built {len(names)} runtime files with {len(sums)} installed hashes")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for arg in ("base", "release", "out"):
        parser.add_argument(arg, type=Path)
    args = parser.parse_args()
    package(args.base.resolve(), args.release.resolve(), args.out.resolve())
