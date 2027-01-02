"""Create an optional IX-Ray RelWithDebInfo overlay. Never edit player files."""
from pathlib import Path
import hashlib
import re
import shutil
import struct

PROFILE = "_appdata_iwp_dev_"
RUN = "Start_IWP_Developer.cmd"
FS = "fsgame_dev.ltx"
SUMS = "SHA256SUMS_Developer.txt"
TOOLS = (b"Spawn Manager", b"Weapon Manager", b"Search Manager", b"Hud Adjust")
HASHLINE = re.compile(r'(-hashfile "bin_dev\\([^"]+)" SHA256[^\n]*?/c:")([a-fA-F0-9]{64})(")')


def digest(file):
    return hashlib.sha256(file.read_bytes()).hexdigest()


def require(condition, message):
    if not condition:
        raise ValueError(message)


def inspect_pe(file):
    data = file.read_bytes()
    require(len(data) > 64 and data[:2] == b"MZ", f"Missing PE header in {file}")
    at = struct.unpack_from("<I", data, 60)[0]
    require(data[at:at+6] == b"PE\0\0\x64\x86" and data[at+24:at+26] == b"\x0b\x02", f"Expected Windows x64 in {file}")


def check_input_abi(folder):
    # The sequencer now imports the input stack lookup from xrEngineCore.
    for name in ("xrGame.dll", "xrEngineCore.dll"):
        require(b"ReceiverBelow@CInput" in (folder / name).read_bytes(), f"Missing 2603 input interface in {name}")


def configure(root, base, dev, names):
    player = (root / "Start_IWP.cmd").read_text(encoding="ascii")
    require("bin_dev" not in player and "-no_debug_panel" not in player, "Unexpected player command line")
    source = root / "fsgame.ltx"
    fs = (source if source.is_file() else base / source.name).read_bytes()
    require(fs.count(b"_appdata_iwp_ix01_") == 1, "Unexpected profile in fsgame.ltx")
    fs = fs.replace(b"_appdata_iwp_ix01_", PROFILE.encode())
    cmd = player.replace("bin\\", "bin_dev\\").replace("fsgame.ltx", FS).replace("_appdata_iwp_ix01_", PROFILE)
    cmd = cmd.replace("SHA256SUMS.txt", SUMS).replace(" bin folder", " bin_dev folder")
    cmd = cmd.replace("P01 bin and", "Developer bin_dev and").replace("Required P01 files missing.", "Required Developer files missing.")
    cmd = cmd.replace(" / DirectX 11.", " Developer / DirectX 11.")
    invocation = r'".\bin_dev\xrEngine.exe" -r4'
    require(cmd.count(invocation) == 1, "Unexpected player launch syntax")
    cmd = cmd.replace(invocation, "echo Numpad 0: free camera. F10 toggles input. Game - Spawn Manager. Ctrl+F10 hides or shows ImGui.\n" +
                      "echo Developer saves and logs are in " + PROFILE + ".\n" +
                      invocation + " -fsltx " + FS)
    # Use developer hashes, even for launchers generated from the player package.
    cmd, count = HASHLINE.subn(lambda m: m[1] + digest(dev / m[2]) + m[4], cmd)
    require(count >= 6 and cmd.count("-hashfile ") == count, "Unsupported launcher integrity checks")
    missing = [f'if not exist "bin_dev\\{name}" goto :broken' for name in names if f'if not exist "bin_dev\\{name}"' not in cmd]
    cmd = cmd.replace('if not exist "' + FS + '"', '\n'.join(missing) + '\nif not exist "' + FS + '"', 1)
    require("bin\\" not in cmd and "_appdata_iwp_ix01_" not in cmd, "Player path leaked into developer launcher")
    return fs, cmd.replace("\n", "\r\n").encode("ascii")


def build(root, dev, base, dest=None):
    """root contains finalized player launcher and bin, base is prepared P01."""
    root, dev, base = map(Path, (root, dev, base))
    target = root if dest is None else Path(dest)
    target.mkdir(parents=True, exist_ok=True)
    player = root / "bin"
    if not (player / "xrEngine.exe").exists():
        player = base / "bin"
    names = sorted(p.name for p in player.iterdir() if p.is_file() and (p.suffix.lower() in (".dll", ".exe") or p.name == "alsoft.ini") and p.name != "xrCompress.exe")
    expected = {"xrEngine.exe", "xrEngineCore.dll", "xrGame.dll", "xrScripts.dll", "xrCore.dll", "xrUI.dll", "xrRender_R4.dll", "imgui.dll", "alsoft.ini"}
    require(expected.issubset(names), "Incomplete player runtime")
    actual = {p.name for p in dev.iterdir() if p.is_file() and p.name != "xrCompress.exe" and (p.suffix.lower() in (".dll", ".exe") or p.name == "alsoft.ini")}
    require(set(names) == actual, "Mismatched runtime files " + str(set(names) ^ actual))
    for name in names:
        if name != "alsoft.ini":
            inspect_pe(dev / name)
    check_input_abi(player)
    check_input_abi(dev)
    data = (dev / "xrGame.dll").read_bytes()
    require(b"anm_bolt_end" in data and b"iwp_knife_chain" in data and b"iwp_detector_release" in data and b"iwp_shot_direction" in data and b"g_sprint_toggle" in data, "Use 2703 engine")
    require(all(key in data for key in TOOLS) and b"count##IT_InGameSpawnManager" in data, "Use RelWithDebInfo with DEBUG_DRAW")
    require(b"count##IT_InGameSpawnManager" not in (player / "xrGame.dll").read_bytes(), "Player binary contains developer tools")
    fs, cmd = configure(root, base, dev, names)
    runtime = target / "bin_dev"
    require(runtime.resolve() not in {player.resolve(), dev.resolve()} and not runtime.is_symlink(), "Developer runtime must be separate")
    runtime.mkdir(exist_ok=True)
    for name in names:
        shutil.copyfile(dev / name, runtime / name)
    (target / FS).write_bytes(fs)
    (target / RUN).write_bytes(cmd)
    notes = (Path(__file__).with_name("Developer_RU.txt")).read_text(encoding="utf-8-sig")
    (target / "Developer_RU.txt").write_bytes(notes.replace("\n","\r\n").encode("utf-8-sig"))
    files = sorted([f"bin_dev/{name}" for name in names] + [FS, RUN, "Developer_RU.txt"])
    (target / SUMS).write_bytes("".join(f"{digest(target / name)}  {name}\r\n" for name in files).encode("ascii"))
    print(f"PASS Developer {len(names)} Windows runtime files, native ImGui spawn menu and separate profile")
    return files + [SUMS]


if __name__ == "__main__":
    import argparse
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("root", type=Path, help="2703 player package with finalized Start_IWP.cmd")
    p.add_argument("dev", type=Path, help="Extracted matching Windows RelWithDebInfo artifact")
    p.add_argument("base", type=Path, help="P01 directory with original fsgame.ltx")
    p.add_argument("dest", type=Path, help="New separate folder for optional Developer package")
    args = p.parse_args()
    if args.dest.exists():
        p.error("Use a new output directory")
    build(args.root, args.dev, args.base, args.dest)
