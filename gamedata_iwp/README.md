# IWP port for IX-Ray

This branch follows IX-Ray default. Keep IWP files separate from stock CoC. The P01f runtime was built from commit f22646871be0d16c89a3f582fc76bd558b0da251. The data patch adds no native code.

## Rebuild P01f game data

Use Git, Python 3.10 or later, LuaJIT and a clean, extracted IWP P01 Win64 directory. Run these commands from the repository root. The output directory must be new and outside the base installation.

~~~powershell
python gamedata_iwp/apply.py C:/IWP-clean/IWP_IXRay_P01 C:/IWP-P01f
$base = "C:/IWP-clean/IWP_IXRay_P01/gamedata"
$data = "C:/IWP-P01f/gamedata"
luajit gamedata_iwp/tests/transfer.lua $data $base
luajit gamedata_iwp/tests/mechanics.lua $data
luajit gamedata_iwp/tests/saves.lua $data
python gamedata_iwp/tests/menu.py $base $data
~~~

The builder applies P01a through P01f in a temporary directory, checks the hashes and writes 84 files to a separate gamedata folder. Keep patch bytes unchanged. Copy that folder over a prepared test installation. Keep a backup of the installation and profile. Start_IWP.patch is a cumulative diff against P01. Its six executable hashes refer to the specific Windows release in [run 52631489250](https://github.com/mmertsae/ixray-1.6-emission/actions/runs/52631489250). For a local build launch bin/xrEngine.exe -r4 from the installation root with the complete matching runtime.

## Build the engine on Windows

Use Visual Studio 2022 with Desktop development with C++, a Windows SDK, Git and CMake 3.26 or later.

~~~powershell
cmake --preset Engine-x64-Windows
cmake --build --preset Engine-x64-Windows-Release --parallel 4
~~~

Use the matching files from build/x64/Engine-Windows/bin/Release together. The engine and data overlay are built separately. On Linux with g++ and sanitizers, run python3 gamedata_iwp/tests/native.py from the repository root for isolated tests of the ranking, knife, bolt and holster code.

## Port notes

- The initial actor position is consumed once, following develop 3adb1855. Check return travel after starting a game on a different map.
- The PDA resolves live ranking entries before sorting, following f84ed46a. Object state checks and corpse cleanup follow 0230eac8 and 2d6d5304. Failed client spawns no longer subscribe stale binders to save events.
- The IWP menu uses IX-Ray startup coordinates. Death accounting adapts develop coc_ironman to the default registry. Saves stay on disk. Manual save restrictions use OnSaveStatus. The cooldown restarts on load.
- Keep the original IWP save version and the on-screen credit Powered by IX-Ray (default branch).
- LuaJIT tests simulate widgets, game objects and network packets. Check real controls, weapon animations, the Rankings tab, character creation, repeated Azazel saves, map round trips and story progression in a separate installation before distribution.
