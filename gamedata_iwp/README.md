# IWP port for IX-Ray

The branch follows IX-Ray default. Two engine commits change NPC weapon selection and the main menu credit. IWP-specific data stays separate from the stock CoC installation.

## Rebuild the P01e game data

Use Git, Python 3.10+ and a clean, extracted IWP P01 Win64 directory. Run these commands from the repository root. The destination must be new and outside the base directory.

~~~powershell
python gamedata_iwp/apply.py C:/IWP-clean/IWP_IXRay_P01 C:/IWP-P01e
luajit gamedata_iwp/tests/transfer.lua C:/IWP-P01e/gamedata C:/IWP-clean/IWP_IXRay_P01/gamedata
~~~

The first command applies P01a through P01e in a temporary directory and checks SHA-256 before copying the 56 changed files to a separate gamedata folder. Keep patch bytes unchanged. The second runs LuaJIT tests with a simulated game world and network packets. It covers the missing packet error, level changes, local routes, cancellation, timeouts and vehicle handling.

The separate Start_IWP.patch records launcher changes since P01. It only applies to the test runtime. The Windows test hotfix also includes the P01c runtime and a launcher that checks its specific DLL hash. Keep that installation separate when testing a new engine build.

## Build the engine on Windows

Use Visual Studio 2022 with Desktop development with C++, a Windows SDK, Git and CMake 3.26 or later.

~~~powershell
cmake --preset Engine-x64-Windows
cmake --build --preset Engine-x64-Windows-Release --parallel 4
~~~

Use the matching binaries from build/x64/Engine-Windows/bin/Release together in a separate test installation. The CMake build and the IWP data overlay are separate steps. Test a round trip between maps, saving and loading, inventory slots, quest rewards and weapon animations in the game before distributing a player build.
