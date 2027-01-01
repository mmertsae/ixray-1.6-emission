# IWP port for IX-Ray - EMISSION mod

This branch follows IX-Ray default. The gamedata folder contains the available loose IWP files. External databases and omitted game resources still require a prepared installation. The 2702 runtime was built from commit 827423ebe31900e8422ac1226d83b950b4d86587. Use the complete runtime, including the matching input interface in xrGame and xrEngineCore.

[Russian project guide](../IWP_PORT.md) · [2702 changes](../CHANGELOG_2702.md)

## Rebuild 2702 game data

Use Git, Python 3.10 or later, LuaJIT and a clean, extracted IWP P01 Win64 directory. Run these commands from the repository root. The output directory must be new and outside the base installation.

~~~powershell
python gamedata_iwp/apply.py C:/IWP-clean/IWP_IXRay_P01 C:/IWP-2702
$base = "C:/IWP-clean/IWP_IXRay_P01/gamedata"
$data = "C:/IWP-2702/gamedata"
luajit gamedata_iwp/tests/transfer.lua $data $base
luajit gamedata_iwp/tests/mechanics.lua $data
luajit gamedata_iwp/tests/saves.lua $data
python gamedata_iwp/tests/menu.py $base $data
python gamedata_iwp/tests/hud_review.py $data
luajit gamedata_iwp/tests/controls_2601.lua $data
luajit gamedata_iwp/tests/controls_2602.lua $data
luajit gamedata_iwp/tests/controls_2701.lua $data
luajit gamedata_iwp/tests/meet_2701.lua $data
luajit gamedata_iwp/tests/story.lua $data
~~~

The builder applies P01a through P01g, 2601, 2602, 2603, 2701 and 2702 in a temporary directory, checks the hashes and writes 124 files to a separate gamedata folder. Keep patch bytes unchanged. Copy that folder over a prepared test installation. Keep a backup of the installation and profile. Start_IWP.patch is a cumulative diff against P01. The builder replaces its six original hashes with the supplied runtime hashes. Use the two matching x64 artifacts from [run 53190879740](https://github.com/mmertsae/ixray-1.6-emission/actions/runs/53190879740). For a local build launch bin/xrEngine.exe -r4 from the installation root with the complete matching runtime.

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
python gamedata_iwp/tools/player.py C:/IWP-clean/IWP_IXRay_P01 C:/ci/Release C:/2702/IWP_IXRay_P01
~~~

## Optional Developer runtime

Build the Engine-x64-Windows-RelWithDebInfo preset from the same commit for the ImGui tools. Use the full matching Windows runtime. To generate the isolated developer overlay, use the finalized player folder containing the 2702 launcher and Release bin, an extracted RelWithDebInfo binary artifact, a clean P01 directory and a fresh output directory. For example

~~~powershell
python gamedata_iwp/tools/developer.py C:/2702/IWP_IXRay_P01 C:/ci/RelWithDebInfo C:/IWP-clean/IWP_IXRay_P01 C:/optional/IWP_IXRay_P01
~~~

Merge the resulting folder with 2702. Start_IWP_Developer.cmd uses bin_dev and fsgame_dev.ltx. The developer profile, logs and saves use _appdata_iwp_dev_. Both builds read the same game data. See tools/Developer_RU.txt for ImGui controls.

Numpad 0 starts free camera in Developer. Escape ends recording. F10 toggles capture and Ctrl + F10 toggles visibility.

## Create the 2701 to 2702 ZIP updates

Use the untouched 2701 SHA256SUMS.txt in the first folder, both clean staging folders from the steps above and a new output folder. The two archives include complete runtimes, 14 changed game files and the launchers with their documentation and manifests. The script reads only manifest entries, excludes local profiles and checks both ZIPs before publishing them to the output directory.

~~~powershell
python gamedata_iwp/tools/update.py C:/2701/IWP_IXRay_P01 C:/2702/IWP_IXRay_P01 C:/optional/IWP_IXRay_P01 C:/2702/updates
~~~

[Weapon setup, timing and casing profiles](WEAPONS_RU.md)

## 2702 regression checks

On Linux with Python and g++ run the isolated tests from the repository root. Use the full gamedata from a test installation with the overlay applied. The 124-file overlay alone lacks unchanged weapon sections.

~~~sh
export ASAN_OPTIONS=detect_leaks=0
base=/path/to/clean-P01/gamedata
data=/path/to/installed-2702/gamedata
python3 gamedata_iwp/tests/hud_native.py "$data" "$base"
for test in native aim ammo_verify actions interrupts interaction; do
  python3 "gamedata_iwp/tests/$test.py" . || exit 1
done
python3 gamedata_iwp/tests/item_info.py . "$data"
python3 gamedata_iwp/tests/weapons_2701.py "$data"
python3 gamedata_iwp/tests/feedback_2702.py "$data"
python3 gamedata_iwp/tests/knife_2702.py
python3 gamedata_iwp/tests/reticle.py "$data" # Append a DXC executable path to also compile the material variants.
~~~

To check the separate original IWP archives, extract only the supplied HUD animations and HUD models into two folders. Run the following read-only test with Python 3. It checks skeleton references, detector timing and the PKM and MDR tracks and both knife attacks. The original assets stay outside the repository.

~~~sh
python3 gamedata_iwp/tests/omf_2702.py /path/to/animations /path/to/models
~~~

- Compare live registry entries by Lua table identity. Two game_object wrappers can be distinct even for a single object and their equality operator is unavailable.
- Direct new game opens the IWP character creator. The selected difficulty is applied on confirmation.
- New profiles start with HUD 52, camera 78 and iron sights 82. Six mounted 1x sights keep the current camera and hands projection. Optics and binoculars keep their zoom logic.
- Enable a chamber for 304 IWP weapon sections. Both AI planners count the loaded round as part of their reload target. Verify old saves in launcher mode and empty weapons after a caliber upgrade.
- Adapt the hide-event fix from upstream develop 3179fb62. A pending hide succeeds without emitting a duplicate event. A rejected hide leaves the next slot unchanged.
- Test cases cover sprint exit, closing the inventory during item use, recovery of slot 16, and casing impacts with material fallbacks. In-game audio and animation timing still need a real play session.

## Port notes

- The initial actor position is consumed once, following develop 3adb1855. Check return travel after starting a game on a different map.
- The PDA resolves live ranking entries before sorting, following f84ed46a. Object state checks and corpse cleanup follow 0230eac8 and 2d6d5304. Failed client spawns no longer subscribe stale binders to save events.
- The IWP menu uses IX-Ray startup coordinates. Death accounting adapts develop coc_ironman to the default registry. Saves stay on disk. Manual save restrictions use OnSaveStatus. The cooldown restarts on load.
- Keep the original IWP save version and the on-screen credit Powered by IX-Ray (default branch).
- LuaJIT tests simulate widgets, game objects and network packets. Check real controls, weapon animations, the Rankings tab, character creation, repeated Azazel saves, map round trips and story progression in a separate installation before distribution.
