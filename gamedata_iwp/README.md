# IWP port for IX-Ray - EMISSION mod

This branch follows IX-Ray default. The gamedata folder contains the available loose IWP files. External databases and omitted game resources still require a prepared installation. The 2602 runtime was built from commit 16def9ac7c0ec9ad8613ca7ea5d518b6cd0717fa. The data patch adds no native code.

[Russian project guide](../IWP_PORT.md) · [2602 changes](../CHANGELOG_2602.md)

## Rebuild 2602 game data

Use Git, Python 3.10 or later, LuaJIT and a clean, extracted IWP P01 Win64 directory. Run these commands from the repository root. The output directory must be new and outside the base installation.

~~~powershell
python gamedata_iwp/apply.py C:/IWP-clean/IWP_IXRay_P01 C:/IWP-2602
$base = "C:/IWP-clean/IWP_IXRay_P01/gamedata"
$data = "C:/IWP-2602/gamedata"
luajit gamedata_iwp/tests/transfer.lua $data $base
luajit gamedata_iwp/tests/mechanics.lua $data
luajit gamedata_iwp/tests/saves.lua $data
python gamedata_iwp/tests/menu.py $base $data
python gamedata_iwp/tests/hud_review.py $data
luajit gamedata_iwp/tests/controls_2601.lua $data
luajit gamedata_iwp/tests/controls_2602.lua $data
luajit gamedata_iwp/tests/story.lua $data
~~~

The builder applies P01a through P01g, 2601 and 2602 in a temporary directory, checks the hashes and writes 108 files to a separate gamedata folder. Keep patch bytes unchanged. Copy that folder over a prepared test installation. Keep a backup of the installation and profile. Start_IWP.patch is a cumulative diff against P01. The builder replaces its six original hashes with the supplied runtime hashes. The previous binaries came from [run 52874247581](https://github.com/mmertsae/ixray-1.6-emission/actions/runs/52874247581). For a local build launch bin/xrEngine.exe -r4 from the installation root with the complete matching runtime.

## Build the engine on Windows

Use Visual Studio 2022 with Desktop development with C++, a Windows SDK, Git and CMake 3.26 or later.

~~~powershell
cmake --preset Engine-x64-Windows
cmake --build --preset Engine-x64-Windows-Release --parallel 4
~~~

Use the matching files from build/x64/Engine-Windows/bin/Release together. The engine and data overlay are built separately. On Linux with g++ and sanitizers, run python3 gamedata_iwp/tests/native.py from the repository root for isolated tests of the ranking, knife, bolt and holster code.

## Reproduce the Windows player update

Use a clean P01 and the matching extracted Windows x64 Release artifact. This generates the cumulative player overlay, the launcher with six local hashes, the original P01c reference patch and the .xrignore rules for duplicate scripts. Run from the repository root with a new destination directory. Preserve Git patch bytes when checking out on Windows.

~~~powershell
python gamedata_iwp/tools/player.py C:/IWP-clean/IWP_IXRay_P01 C:/ci/Release C:/2602/IWP_IXRay_P01
~~~

## Optional Developer runtime

Build the Engine-x64-Windows-RelWithDebInfo preset from the same commit for the ImGui tools. Use the full matching Windows runtime. To generate the isolated developer overlay, use the finalized player folder containing the 2602 launcher and Release bin, an extracted RelWithDebInfo binary artifact, a clean P01 directory and a fresh output directory. For example

~~~powershell
python gamedata_iwp/tools/developer.py C:/2602/IWP_IXRay_P01 C:/ci/RelWithDebInfo C:/IWP-clean/IWP_IXRay_P01 C:/optional/IWP_IXRay_P01
~~~

Merge the resulting folder with 2602. Start_IWP_Developer.cmd uses bin_dev and fsgame_dev.ltx. The developer profile, logs and saves use _appdata_iwp_dev_. Both builds read the same game data. See tools/Developer_RU.txt for ImGui controls.

Numpad 0 starts free camera in Developer. Escape ends recording. F10 toggles capture and Ctrl + F10 toggles visibility.

## 2602 regression checks

On Linux with Python and g++ run the isolated tests from the repository root.

~~~sh
export ASAN_OPTIONS=detect_leaks=0
python3 gamedata_iwp/tests/hud_native.py "$data" "$base"
for test in native aim ammo_verify actions interrupts; do
  python3 "gamedata_iwp/tests/$test.py" . || exit 1
done
~~~

- Compare live registry entries by Lua table identity. Two game_object wrappers can be distinct even for a single object and their equality operator is unavailable.
- Direct new game opens the IWP character creator. The selected difficulty is applied on confirmation.
- In gameplay options, ads_fov defaults to the regular camera angle. Set it equal to fov to follow camera changes. Aiming retains the same hands projection. Optics and binoculars keep their zoom logic.
- Enable a chamber for 304 IWP weapon sections. Both AI planners count the loaded round as part of their reload target. Verify old saves in launcher mode and empty weapons after a caliber upgrade.
- Adapt the hide-event fix from upstream develop 3179fb62. A pending hide succeeds without emitting a duplicate event. A rejected hide leaves the next slot unchanged.
- Test cases cover sprint exit, closing the inventory during item use, recovery of slot 16, and casing impacts with material fallbacks. In-game audio and animation timing still need a real play session.

## Port notes

- The initial actor position is consumed once, following develop 3adb1855. Check return travel after starting a game on a different map.
- The PDA resolves live ranking entries before sorting, following f84ed46a. Object state checks and corpse cleanup follow 0230eac8 and 2d6d5304. Failed client spawns no longer subscribe stale binders to save events.
- The IWP menu uses IX-Ray startup coordinates. Death accounting adapts develop coc_ironman to the default registry. Saves stay on disk. Manual save restrictions use OnSaveStatus. The cooldown restarts on load.
- Keep the original IWP save version and the on-screen credit Powered by IX-Ray (default branch).
- LuaJIT tests simulate widgets, game objects and network packets. Check real controls, weapon animations, the Rankings tab, character creation, repeated Azazel saves, map round trips and story progression in a separate installation before distribution.
