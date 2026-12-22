"""Emulator setup: generated build files using SDK and injector submodules."""
import re
TEMPLATES = {
    'emulator/build-plugin.ps1': r"""param([ValidateSet('Debug', 'Release')][string]$Configuration = 'Release', [switch]$Clean)
$ErrorActionPreference = 'Stop'
$root = $PSScriptRoot
$wrapper = Join-Path $root '{{SDK_WRAPPER}}'
if (-not (Test-Path -LiteralPath $wrapper)) {
    throw 'SDK missing. Run git submodule update --init --recursive.'
}
$outputDir = Join-Path $root 'data/{{PLUGIN_SUBDIR}}'
New-Item -ItemType Directory -Force -Path $outputDir | Out-Null
$makeArgs = @('-Project', (Join-Path $root 'source/module.json'))
if ('{{HELPER_PLATFORM}}' -eq 'psp') { $makeArgs += @('-Configuration', $Configuration) }
if ($Clean) { $makeArgs += '-Clean' }
& powershell -NoProfile -ExecutionPolicy Bypass -File $wrapper @makeArgs
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
if ($Clean) { exit 0 }
$binary = Join-Path $outputDir '{{PROJECT_NAME}}{{TARGET_EXTENSION}}'
if (-not (Test-Path -LiteralPath $binary)) { throw "Build did not produce $binary" }

# The settings description and its texts next to the plugin, where FusionFixHub and fusionfix.io read them
$sidecars = @(@{ Source = Join-Path $root 'source/settings.json'; Name = '{{PROJECT_NAME}}.asisettings.json' })
foreach ($text in Get-ChildItem -LiteralPath (Join-Path $root 'text') -Filter '*.json') { $sidecars += @{ Source = $text.FullName; Name = '{{PROJECT_NAME}}.asisettings.' + $text.BaseName + '.json' } }
foreach ($sidecar in $sidecars) { Copy-Item -LiteralPath $sidecar.Source -Destination (Join-Path $outputDir $sidecar.Name) -Force }

# Replace only a plugin the developer has already installed; preserve its settings file.
$envFile = Join-Path $root '.env'
if (Test-Path -LiteralPath $envFile) {
    foreach ($line in Get-Content -LiteralPath $envFile) {
        if ($line -match '^\s*{{EMULATOR_ENV_KEY}}\s*=\s*(.*?)\s*$') {
            $install = $Matches[1].Trim('"', "'")
            if ($install) {
                $folder = Join-Path $install '{{PLUGIN_SUBDIR}}'
                $target = Join-Path $folder '{{PROJECT_NAME}}{{TARGET_EXTENSION}}'
                if (Test-Path -LiteralPath $target) {
                    Copy-Item -LiteralPath $binary -Destination $target -Force
                    foreach ($sidecar in $sidecars) { Copy-Item -LiteralPath $sidecar.Source -Destination (Join-Path $folder $sidecar.Name) -Force }
                }
            }
        }
    }
}
""",
    'emulator/premake5.lua': r"""newoption { trigger = "with-version", value = "STRING", description = "Release version" }

require "vstudio"

-- {{MSBUILD_PLATFORM}} as a Visual Studio platform of its own (as premake-consoles does for
-- consoles); the project is a Makefile one, so no MSBuild platform files are needed.
premake.vstudio.vs2010_architectures.{{HELPER_PLATFORM}} = "{{MSBUILD_PLATFORM}}"
premake.api.addAllowed("system", "{{HELPER_PLATFORM}}")

workspace "{{PROJECT_NAME}}"
   configurations { "Release", "Debug" }
   platforms { "{{MSBUILD_PLATFORM}}" }
   system "{{HELPER_PLATFORM}}"
   bindirs { "$(PATH)" } -- unknown VS platform: keep the system PATH for the build commands
   location "build"
   startproject "{{PROJECT_NAME}}"

project "{{PROJECT_NAME}}"
   kind "Makefile"
   language "{{PLUGIN_LANGUAGE}}"
   cppdialect "C++17"
   targetdir "data/{{PLUGIN_SUBDIR}}"
   targetextension "{{TARGET_EXTENSION}}"
   files { "source/**.c", "source/**.cpp", "source/**.h", "source/**.hpp", "source/makefile", "source/module.json", "source/exports.exp", "data/**.ini" }
   files { "source/settings.json", "text/*.json" }
   includedirs { "source/includes", "external/injector/include" }
   files { "external/injector/include/{{HELPER_PLATFORM}}/**.h", "external/injector/include/{{HELPER_PLATFORM}}/**.hpp" }
   local command = 'powershell -NoProfile -ExecutionPolicy Bypass -File "' .. path.getabsolute("build-plugin.ps1") .. '" -Configuration "%{cfg.buildcfg}"'
   buildcommands { command }
   rebuildcommands { command .. ' -Clean', 'if errorlevel 1 exit /b %errorlevel%', command }
   cleancommands { command .. ' -Clean' }
   -- Build commands always exist, including on CI where .env is absent.
   local env = io.readfile(path.join(_SCRIPT_DIR, ".env")) or ""
   for line in env:gmatch("[^\r\n]+") do
      local key, value = line:match("^%s*([%w_]+)%s*=%s*(.-)%s*$")
      if key == "{{EMULATOR_ENV_KEY}}" and value ~= "" then
         value = value:gsub('^"', ''):gsub('"$', ''):gsub("^'", ''):gsub("'$", '')
         debugdir(value)
         debugcommand(path.join(value, "{{EMULATOR_EXE}}"))
      end
   end
""",
    'emulator/readme.md': r"""# {{PROJECT_NAME}}

A {{TARGET_PROFILE}} guest plugin. Implement the game-specific patches in `source/main.c`.

## Build

On Windows, initialize the toolchain submodule with `git submodule update --init --recursive`,
then run `powershell -NoProfile -ExecutionPolicy Bypass -File build-plugin.ps1`.
The SDK submodule contains the Windows MIPS toolchain used by WidescreenFixesPack.
Both SDK module builders read `source/module.json`, support paths containing spaces,
and keep intermediate files separate. Update the manifest when adding source files.

Alternatively, run `premake5.bat` and open `build/{{PROJECT_NAME}}.{{SOLUTION_EXTENSION}}`.
Visual Studio invokes the same SDK build through its {{MSBUILD_PLATFORM}} platform. For PSP, Debug enables the starter's hook diagnostics and adds debug symbols while retaining
the optimized guest code; Release omits the starter hook diagnostics.
The shared logger remains available in both configurations. Select Debug with
`build-plugin.ps1 -Configuration Debug` or the Visual Studio configuration.
PS2 configurations retain their existing SDK flags. Both use the same output path.

Run `release.bat` to package `data/` and the helper licenses. CI builds and packages
the same output without requiring an emulator or a local `.env`.

## Install and debug

Extract the archive into the emulator directory. The plugin is placed at
`{{PLUGIN_SUBDIR}}/{{PROJECT_NAME}}{{TARGET_EXTENSION}}`.

For PSP, enable plugins in PPSSPP. `plugin.ini` restricts loading to your selected
disc IDs; `source/main.c` also checks the internal game module name. Verify both
against your game build. Real PSP hardware is not supported by this starter.

For PS2, use PCSX2F or PCSX2 with the compatible **PCSX2 Plugin Injector** installed.
The ELF is a guest EE plugin, not a desktop PCSX2 graphics/input plugin. Verify the
game CRCs and enable 128 MB RAM. The injector assigns the ELF a dynamic base,
private stack and heap. The SDK module runtime runs global C++ constructors before
calling `init`; exceptions and RTTI are disabled. The starter performs no patches.

To replace an already installed binary after a build, create a git-ignored `.env`:

```dotenv
{{EMULATOR_ENV_KEY}}=C:/Emulators/MyEmulator
```

Quotes and trailing slashes are optional. The PSP layout assumes a portable PPSSPP
`memstick` directory; adjust `PLUGIN_SUBDIR` paths in the build script and package if
you use another memory-stick location. Regenerate the solution to update the debugger
path. The default executable is `{{EMULATOR_EXE}}`; select the game in the emulator.
Builds preserve the installed settings file and only replace an existing plugin and its
settings description.

## Settings

`source/settings.json` describes the settings (FusionFixUtils `asi_settings/SPEC.md`, Console plugins), with its
texts in `text/<lang>.json`. Builds copy them next to the plugin as `{{PROJECT_NAME}}.asisettings*.json`; the values
live in `{{PROJECT_NAME}}.cfg` next to the plugin.

## Shared helpers

MIPS injection, patterns, INI parsing and logging helpers come from the
`external/injector` submodule. C APIs and standalone C++ hook/patch handles are
available under `include/{{HELPER_PLATFORM}}`; see its `hooks.md` for memory,
cache and register contracts. Keep `licenses/EmulatorHelpers.txt` and the embedded
`rini`/`nanoprintf` notices when redistributing. Update the submodule to update helpers.
Record signatures, game builds and patch evidence in `docs/research/`.

## License

[{{LICENSE_SPDX}}](license). Third-party helper licenses also apply.
""",
    'emulator/release.bat': r"""@echo off
setlocal
cd /d "%~dp0"
if not exist "data\{{PLUGIN_SUBDIR}}\{{PROJECT_NAME}}{{TARGET_EXTENSION}}" exit /b 1
if exist "{{PROJECT_NAME}}.zip" del "{{PROJECT_NAME}}.zip"
7z a "{{PROJECT_NAME}}.zip" ".\data\*" ".\licenses\*" {{PACKAGE_EXCLUDES}} -xr!*.objects -xr!*.map -xr!*.o -xr!*.elf~ -xr!*.gitkeep
exit /b %errorlevel%
""",
    'psp/source/main.c': r"""#include <pspsdk.h>
#include <pspkernel.h>
#include <string.h>
#include "includes/plugin_api.h"

#define MODULE_NAME "{{PSP_MODULE_NAME}}"
#define GAME_MODULE "{{PSP_GAME_MODULE}}"
#define PLUGIN_PATH "ms0:/PSP/PLUGINS/{{PROJECT_NAME}}/{{PROJECT_NAME}}"
PSP_MODULE_INFO(MODULE_NAME, PSP_MODULE_USER, 1, 0);
#ifdef __cplusplus
PSP_HEAP_SIZE_KB(256);
static_assert(sizeof(MODULE_NAME) - 1 < 28, "PSP module names must be shorter than 28 bytes");
#else
_Static_assert(sizeof(MODULE_NAME) - 1 < 28, "PSP module names must be shorter than 28 bytes");
#endif

static void Init(void)
{
    logger.SetPath(PLUGIN_PATH ".log");
    inireader.SetIniPath(PLUGIN_PATH ".cfg");
    char message[] = "{{PROJECT_NAME}} initialized";
    logger.Write(message);
    // Add game-version-checked MIPS patches here; validate every pattern match.
    // Flush caches after writing instructions.
    sceKernelDcacheWritebackAll();
    sceKernelIcacheClearAll();
}

static int StartPlugin(void)
{
    if (sceIoDevctl("kemulator:", 3, NULL, 0, NULL, 0) != 0) return 0;
    SceUID modules[64];
    int count = 0, found = 0;
    if (sceKernelGetModuleIdList(modules, sizeof(modules), &count) < 0) return 0;
    if (count > 64) count = 64;
    for (int i = 0; i < count; ++i) {
        SceKernelModuleInfo info;
        memset(&info, 0, sizeof(info));
        info.size = sizeof(info);
        if (sceKernelQueryModuleInfo(modules[i], &info) < 0) continue;
        if (strcmp(info.name, GAME_MODULE) == 0) {
            injector.SetGameBaseAddress(info.text_addr, info.text_size);
            pattern.SetGameBaseAddress(info.text_addr, info.text_size);
            found = 1;
        } else if (strcmp(info.name, MODULE_NAME) == 0) {
            injector.SetModuleBaseAddress(info.text_addr, info.text_size);
        }
    }
    if (found) Init();
    return 0;
}

#ifdef __cplusplus
// The SDK CRT initializes the heap and constructors before calling main.
int main(int argc, char** argv)
{
    (void)argc; (void)argv;
    StartPlugin();
    sceKernelSleepThread(); // Keep the PRX resident, as in the PSP CLEO plugin.
    return 0;
}
#else
int module_start(SceSize args, void* argp)
{
    (void)args; (void)argp;
    return StartPlugin();
}
#endif
""",
    'psp/source/makefile': r"""CONFIGURATION ?= Release
.PHONY: all clean
all:
	powershell -NoProfile -ExecutionPolicy Bypass -File "../external/pspsdk/plugins/build-module.ps1" -Project module.json -Configuration "$(CONFIGURATION)"
clean:
	powershell -NoProfile -ExecutionPolicy Bypass -File "../external/pspsdk/plugins/build-module.ps1" -Project module.json -Configuration "$(CONFIGURATION)" -Clean
""",
    'psp/source/exports.exp': r"""PSP_BEGIN_EXPORTS
PSP_EXPORT_START(syslib, 0, 0x8000)
PSP_EXPORT_FUNC(module_start)
PSP_EXPORT_VAR(module_info)
PSP_EXPORT_END
PSP_END_EXPORTS
""",
    'psp/source/includes/plugin_api.h': r"""#pragma once
// The shared helpers are compiled as C even when the plugin is C++.
#ifdef __cplusplus
extern "C" {
#endif
#include <psp/injector.h>
#include <psp/patterns.h>
#include <psp/inireader.h>
#include <psp/log.h>
#ifdef __cplusplus
}
#endif
#ifdef __cplusplus
#include <psp/hooks.hpp>
#include <psp/patches.hpp>
#endif
""",
    'pcsx2/source/main.c': r"""#include <stdint.h>
#include "includes/plugin_api.h"

// These symbol names are the loader ABI. Keep them in the ELF symbol table.
#ifdef __cplusplus
extern "C" {
#endif
#include <ps2/plugin_settings.h>
int CompatibleCRCList[] = { {{PS2_CRCS}} };
int PCSX2Data[PCSX2Data_Size] = { 1 };
char OSDText[OSDStringNum][OSDStringSize] = { { 1 } };
char PluginData[MaxIniSize] = { 1 };
// The emulator keeps the settings in <plugin>.cfg next to the plugin; read them with PCSX2F_IniRequest
PCSX2F_SETTINGS_API();
uint32_t PCSX2FSettingsFormat = 1;

void init(void)
{
    logger.SetBuffer(OSDText, OSDStringNum, OSDStringSize);
    char message[] = "{{PROJECT_NAME}} initialized";
    logger.Write(message);
    // Identify the supported executable and configure pattern scan bounds before
    // installing game-specific MIPS patches. Do not reuse another game's addresses.
}
#ifdef __cplusplus
}
#endif

int main(void) { return 0; }
""",
    'pcsx2/source/makefile': r""".PHONY: all clean
all:
	powershell -NoProfile -ExecutionPolicy Bypass -File "../external/ps2sdk/plugins/build-module.ps1" -Project module.json
clean:
	powershell -NoProfile -ExecutionPolicy Bypass -File "../external/ps2sdk/plugins/build-module.ps1" -Project module.json -Clean
""",
    'pcsx2/source/includes/plugin_api.h': r"""#pragma once
// Preserve the loader ABI and link C++ plugin code to the C helpers.
#ifdef __cplusplus
extern "C" {
#endif
#include <ps2/pcsx2f_api.h>
#include <ps2/patterns.h>
#include <ps2/injector.h>
#include <ps2/inireader.h>
#include <ps2/log.h>
#ifdef __cplusplus
}
#endif
#ifdef __cplusplus
#include <ps2/hooks.hpp>
#include <ps2/patches.hpp>
#endif
""",
}


CPP_TEMPLATES = {
    'psp/source/includes/plugin_api.h': r"""#pragma once
#include <psp/injector.hpp>
#include <psp/safetymips.hpp>
#include <psp/hooks_guest.h>
#include <psp/memalloc.h>
extern "C" {
#include <psp/patterns.h>
#include <psp/inireader.h>
#include <psp/log.h>
}
""",
    'pcsx2/source/includes/plugin_api.h': r"""#pragma once
#include <stdlib.h>
#include <ps2/injector.hpp>
#include <ps2/safetymips.hpp>
#include <ps2/game_abi.hpp>
#include <ps2/hooks_guest.h>
extern "C" {
#include "guest_module.h"
#include <ps2/pcsx2f_api.h>
#include <ps2/patterns.h>
#include <ps2/inireader.h>
#include <ps2/log.h>
extern const PCSX2FModuleContext* PCSX2FContext;
}
""",
}


# Dolphin (GameCube): a Windows x64 plugin in Dolphin's process, built from the native starter, plus a module for the
# GameCube's processor. The sample targets Resident Evil Code: Veronica X; its disc ID, pattern and hook are examples.
DOLPHIN_TEMPLATES = {
    'source/dllmain.cpp': r"""#include <common.hxx>
#include "FixSettings.hpp"

import common;
import Game;

// The settings description for in-game menus, FusionFixHub and fusionfix.io
ASI_SETTINGS_EXPORT(FixSettings())

void Init()
{
    FixSettings();
    asi_settings::LiveLink::Start();
    Game::Init();
}

// Dolphin can load several of these plugins. Each one starts right here instead of at the first call of a hooked
// system function: that hook would be taken out by one plugin while another one's hook still jumps to it.
extern "C" void __declspec(dllexport) InitializeASI()
{
    static std::once_flag flag;
    std::call_once(flag, Init);
}

BOOL APIENTRY DllMain(HMODULE hModule, DWORD reason, LPVOID lpReserved)
{
    if (reason == DLL_PROCESS_ATTACH)
    {
        if (!IsUALPresent()) { std::thread(InitializeASI).detach(); }
    }
    return TRUE;
}
""",
    'source/Game.ixx': r"""module;

#include <common.hxx>
#include "FixSettings.hpp"
#include <dolphin/plugin.h>
#include "module/ModuleData.h"
#include "module/ModuleCode.h"

export module Game;

// A thread watches Dolphin's emulated memory. While one of the discs below runs, it puts the module (module/Module.cpp)
// into the game, finds the places to change by pattern and writes their addresses into the module's data; the module
// hooks the game there. See dolphin/plugin.h in the injector submodule.
//
// Example: Resident Evil Code: Veronica X (USA, GCDE08). MAIN.SkipIntro skips the logo and the title movie. Replace the
// disc IDs, the pattern, the hook and the setting with the plugin's own.

namespace
{
    // The supported discs: the game ID at the start of the disc header
    constexpr std::string_view DiscIDs[] = { {{DOLPHIN_DISC_IDS}} };

    using namespace DolphinGame;

    class GamePlugin : public DolphinPlugin<ModuleData>
    {
        // The game's main program is loaded at the start of the memory
        static hook::pattern Find(std::string_view bytes)
        {
            return hook::pattern(Dolphin::GameMemoryStart, Dolphin::GameMemoryStart + 0x500000, bytes);
        }

        bool Detect() override
        {
            return std::ranges::find(DiscIDs, Dolphin::GameID()) != std::end(DiscIDs);
        }

        // Until the game has set up its heaps for good, it can give up the heap the module is in, and the module is
        // loaded again: no hooks before that. Example: this game uses five heaps once its start-up screens are over.
        static bool HeapsReady()
        {
            const auto heaps = Dolphin::Heaps();
            return heaps.size() == 5 && std::all_of(heaps.begin(), heaps.end(), [](const auto& heap) { return heap.size != 0; });
        }

        bool IntroHooked() override
        {
            return Dolphin::IsHooked(Data().logoCall);
        }

        void FindIntro() override
        {
            // Example: the call of the function that shows the logo and the title movie, after a check whether a demo
            // follows
            auto logo = Find("80 0D ? ? 2C 00 00 00 40 82 00 24 ? ? ? ? 2C 03 00 00 41 82 00 5C 3C 60 00 30 38 03 00 08");
            if (logo.empty() || !HeapsReady())
                return;
            Data().logoCall = Address(logo.get_first<uint32_t>(12));
            SetHooks();
        }

        // Called while MAIN.DoorSkip, MAIN.UnthrottleEmuDuringDoorSkip or MAIN.LightSyncRGB is on; the example has none
        void UpdateRooms(bool moduleLoaded, bool retry) override
        {
        }

        void Forget() override
        {
        }
    };
}

export namespace Game
{
    void Init()
    {
        static auto& plugin = *new GamePlugin;
        plugin.Start(FixSettings(), Module);
    }
}
""",
    'source/module/ModuleData.h': r"""#pragma once
#include <dolphin/module/module.h>

// Shared by the plugin (Game.ixx) and the module (Module.cpp). dolphin/plugin.h uses the fields skipIntro, doorSkip,
// changes and loading; add the plugin's own fields after them.
struct ModuleData
{
    // Settings, written by the plugin whenever they change
    GameWord skipIntro;
    GameWord doorSkip;

    // Addresses in the running game, 0 until the plugin has found them
    GAME_POINTER(uint32_t, logoCall);   // example: the call of the function that shows the logo and the title movie
    GameWord changes;                   // counts up when the hooks have to be set (again)

    // Written by the module
    GameWord loading;                   // 1 while the game loads the next area; the example doesn't report it
    GameWord logoCalls;                 // example: how often the hook has ended the logo and the title movie
};
""",
    'source/module/Module.cpp': r"""// Runs on the GameCube's processor, inside the game. build-module.ps1 compiles it into ModuleCode.h. The plugin finds
// the addresses in the running game and writes them into Data; the module hooks the game there.
// The hook below is an example for Resident Evil Code: Veronica X: replace it with the plugin's own.
#include <dolphin/module/injector.hpp>
#include "ModuleData.h"

extern "C"
{
    volatile ModuleData Data;
}

// Example: the function that shows the logo and the title movie returns 1 when they are over
injector::hook_back<int (*)()> hbLogo;
int LogoHook()
{
    if (Data.skipIntro)
    {
        Data.logoCalls = Data.logoCalls + 1;
        return 1;
    }
    return hbLogo.fun();
}

uint32_t installedChanges;

void ModuleStart()
{
}

// Every frame, before the game's frame interrupt handler: sets the hooks when the plugin has found new addresses
void ModuleFrame()
{
    if (installedChanges != Data.changes)
    {
        installedChanges = Data.changes;
        if (Data.logoCall)
            hbLogo.fun = injector::MakeCALL(Data.logoCall, LogoHook).get();
    }
}
""",
    'source/module/ModuleCode.h': r"""#pragma once

// Written by build-module.ps1, do not edit
// Sources: baf448710e8bed12a21b6eb2cc98c691db813cfc8aaebbcd6ed20104bcf2ad3f

inline constexpr uint32_t ModuleCode[] =
{
    0x46464D44, 0xBAF44871, 0x00000BA0, 0x00000350, 0x00000378, 0x00000594, 0x7C0802A6, 0x9421FFF0,
    0x90010014, 0x3C600000, 0x80830568, 0x28040000, 0x4182001C, 0x38630568, 0x80830014, 0x38840001,
    0x90830014, 0x38600001, 0x48000014, 0x3C600000, 0x80630580, 0x7C6903A6, 0x4E800421, 0x80010014,
    0x38210010, 0x7C0803A6, 0x4E800020, 0x4E800020, 0x7C0802A6, 0x9421FFF0, 0x3C800000, 0x90010014,
    0x3C600000, 0x38840568, 0x80A30584, 0x80C4000C, 0x7C053040, 0x41820038, 0x80A4000C, 0x90A30584,
    0x80640008, 0x28030000, 0x41820024, 0x3C600000, 0x38630568, 0x80630008, 0x3C800000, 0x38840018,
    0x4800001D, 0x3C800000, 0x90640580, 0x80010014, 0x38210010, 0x7C0803A6, 0x4E800020, 0x7C0802A6,
    0x9421FFE0, 0x90010024, 0x3CA00000, 0x80C50594, 0x93C10018, 0x7C7E1B78, 0x28060000, 0x93A10014,
    0x41820054, 0x38650594, 0x38A3FFF8, 0x38600000, 0x7CC903A6, 0x84C5000C, 0x7C06F040, 0x41820010,
    0x3863000C, 0x4200FFF0, 0x48000020, 0x3CA00000, 0x38A50594, 0x7C651A14, 0x80A3000C, 0x80DE0000,
    0x7C053040, 0x4182000C, 0x7FC3F378, 0x48000008, 0x38630008, 0x83A30000, 0x57A307CA, 0x6C634800,
    0x28030001, 0x40820058, 0x7C7E2050, 0x3C830200, 0x7484FC00, 0x40820060, 0x3C804800, 0x60840001,
    0x546301BA, 0x7C642378, 0x7FC3F378, 0x4800008D, 0x28030000, 0x38600000, 0x40820068, 0x73A30002,
    0x57A33032, 0x7C633670, 0x5463003A, 0x41820008, 0x3BC00000, 0x7C63F214, 0x48000048, 0x3C800000,
    0x3864058C, 0x80630004, 0x3CC00000, 0x38A00002, 0x48000018, 0x3C800000, 0x3864058C, 0x80630004,
    0x3CC00000, 0x38A00003, 0x28030000, 0x38600000, 0x90A60588, 0x4082000C, 0x97C4058C, 0x90A40004,
    0x83C10018, 0x83A10014, 0x80010024, 0x38210020, 0x7C0803A6, 0x4E800020, 0x54650780, 0x6CA58000,
    0x28050000, 0x38A00001, 0x4082004C, 0x3CE00000, 0x80C70594, 0x28060000, 0x41820064, 0x39070594,
    0x7CC903A6, 0x38A00000, 0x3928FFF8, 0x39000000, 0x8549000C, 0x7C0A1840, 0x41820068, 0x38A50001,
    0x3908000C, 0x4200FFEC, 0x28060080, 0x38A00004, 0x4082002C, 0x3C800000, 0x38C4058C, 0x80C60004,
    0x28060000, 0x3CC00000, 0x90A60588, 0x408200BC, 0x9464058C, 0x90A40004, 0x480000B0, 0x1CA6000C,
    0x39070594, 0x7CA82A14, 0x90650004, 0x81030000, 0x91050008, 0x38A60001, 0x90A70594, 0x4800002C,
    0x3CC00000, 0x38C60594, 0x7CC64214, 0x80E30000, 0x8106000C, 0x7C074040, 0x4182000C, 0x80E30000,
    0x90E60008, 0x7CA62B78, 0x1CA6000C, 0x3CC00000, 0x38C60594, 0x7CA62A14, 0x9085000C, 0x80A30000,
    0x7C052040, 0x41820038, 0x54650034, 0x38C30004, 0x7C053040, 0x90830000, 0x4080001C, 0x7C0028AC,
    0x7C0004AC, 0x7C002FAC, 0x38A50020, 0x7C053040, 0x4180FFEC, 0x7C0004AC, 0x4C00012C, 0x3C600000,
    0x38A00000, 0x90A30588, 0x7CA32B78, 0x4E800020, 0x7C0802A6, 0x9421FFF0, 0x3C600000, 0x386304F4,
    0x90010014, 0x4800003D, 0x80010014, 0x38210010, 0x7C0803A6, 0x4E800020, 0x7C0802A6, 0x9421FFF0,
    0x3C600000, 0x38630070, 0x90010014, 0x48000015, 0x80010014, 0x38210010, 0x7C0803A6, 0x4E800020,
    0x9421FF00, 0x7C0802A6, 0x90010104, 0x7CA000A6, 0x90A10008, 0x60A52000, 0x7CA00124, 0x4C00012C,
    0x7CB0E2A6, 0x90A1000C, 0x38A00000, 0x7CB0E3A6, 0xD8010010, 0xF0010080, 0xD8210018, 0xF0210088,
    0xD8410020, 0xF0410090, 0xD8610028, 0xF0610098, 0xD8810030, 0xF08100A0, 0xD8A10038, 0xF0A100A8,
    0xD8C10040, 0xF0C100B0, 0xD8E10048, 0xF0E100B8, 0xD9010050, 0xF10100C0, 0xD9210058, 0xF12100C8,
    0xD9410060, 0xF14100D0, 0xD9610068, 0xF16100D8, 0xD9810070, 0xF18100E0, 0xD9A10078, 0xF1A100E8,
    0xFC00048E, 0xD80100F0, 0x7C6903A6, 0x4E800421, 0x38A00000, 0x7CB0E3A6, 0xC80100F0, 0xFDFE058E,
    0xE0010080, 0xC8010010, 0xE0210088, 0xC8210018, 0xE0410090, 0xC8410020, 0xE0610098, 0xC8610028,
    0xE08100A0, 0xC8810030, 0xE0A100A8, 0xC8A10038, 0xE0C100B0, 0xC8C10040, 0xE0E100B8, 0xC8E10048,
    0xE10100C0, 0xC9010050, 0xE12100C8, 0xC9210058, 0xE14100D0, 0xC9410060, 0xE16100D8, 0xC9610068,
    0xE18100E0, 0xC9810070, 0xE1A100E8, 0xC9A10078, 0x80A1000C, 0x7CB0E3A6, 0x80A10008, 0x7CA00124,
    0x4C00012C, 0x80010104, 0x7C0803A6, 0x38210100, 0x4E800020, 0x7C0802A6, 0x9421FFE0, 0x3C600000,
    0x3CA00000, 0x38830568, 0x38650568, 0x7C032040, 0x90010024, 0x93A10014, 0x93C10018, 0x41820030,
    0x7C832050, 0x3884FFFC, 0x5484F0BE, 0x3BC40001, 0x3BA3FFFC, 0x847D0004, 0x7C6903A6, 0x4E800421,
    0x3BDEFFFF, 0x281E0000, 0x4181FFEC, 0x4BFFFB21, 0x83C10018, 0x83A10014, 0x80010024, 0x38210020,
    0x7C0803A6, 0x4E800020,
};

inline constexpr ModuleRelocation ModuleRelocations[] =
{
    { ModuleRelocation::High, 0x26, 0x568 },
    { ModuleRelocation::Low, 0x2A, 0x568 },
    { ModuleRelocation::Low, 0x36, 0x568 },
    { ModuleRelocation::High, 0x4E, 0x580 },
    { ModuleRelocation::Low, 0x52, 0x580 },
    { ModuleRelocation::High, 0x7A, 0x568 },
    { ModuleRelocation::High, 0x82, 0x584 },
    { ModuleRelocation::Low, 0x86, 0x568 },
    { ModuleRelocation::Low, 0x8A, 0x584 },
    { ModuleRelocation::Low, 0x9E, 0x584 },
    { ModuleRelocation::High, 0xAE, 0x568 },
    { ModuleRelocation::Low, 0xB2, 0x568 },
    { ModuleRelocation::High, 0xBA, 0x18 },
    { ModuleRelocation::Low, 0xBE, 0x18 },
    { ModuleRelocation::High, 0xC6, 0x580 },
    { ModuleRelocation::Low, 0xCA, 0x580 },
    { ModuleRelocation::High, 0xEA, 0x594 },
    { ModuleRelocation::Low, 0xEE, 0x594 },
    { ModuleRelocation::Low, 0x106, 0x594 },
    { ModuleRelocation::High, 0x12E, 0x594 },
    { ModuleRelocation::Low, 0x132, 0x594 },
    { ModuleRelocation::High, 0x1BE, 0x58C },
    { ModuleRelocation::Low, 0x1C2, 0x58C },
    { ModuleRelocation::High, 0x1CA, 0x588 },
    { ModuleRelocation::High, 0x1D6, 0x58C },
    { ModuleRelocation::Low, 0x1DA, 0x58C },
    { ModuleRelocation::High, 0x1E2, 0x588 },
    { ModuleRelocation::Low, 0x1F2, 0x588 },
    { ModuleRelocation::Low, 0x1FA, 0x58C },
    { ModuleRelocation::High, 0x22E, 0x594 },
    { ModuleRelocation::Low, 0x232, 0x594 },
    { ModuleRelocation::Low, 0x23E, 0x594 },
    { ModuleRelocation::High, 0x276, 0x58C },
    { ModuleRelocation::Low, 0x27A, 0x58C },
    { ModuleRelocation::High, 0x286, 0x588 },
    { ModuleRelocation::Low, 0x28A, 0x588 },
    { ModuleRelocation::Low, 0x292, 0x58C },
    { ModuleRelocation::Low, 0x2A2, 0x594 },
    { ModuleRelocation::Low, 0x2BA, 0x594 },
    { ModuleRelocation::High, 0x2C2, 0x594 },
    { ModuleRelocation::Low, 0x2C6, 0x594 },
    { ModuleRelocation::High, 0x2EE, 0x594 },
    { ModuleRelocation::Low, 0x2F2, 0x594 },
    { ModuleRelocation::High, 0x33E, 0x588 },
    { ModuleRelocation::Low, 0x346, 0x588 },
    { ModuleRelocation::High, 0x35A, 0x4F4 },
    { ModuleRelocation::Low, 0x35E, 0x4F4 },
    { ModuleRelocation::High, 0x382, 0x70 },
    { ModuleRelocation::Low, 0x386, 0x70 },
    { ModuleRelocation::High, 0x4FE, 0x568 },
    { ModuleRelocation::High, 0x502, 0x568 },
    { ModuleRelocation::Low, 0x506, 0x568 },
    { ModuleRelocation::Low, 0x50A, 0x568 },
    { ModuleRelocation::Word, 0xC, 0x350 },
    { ModuleRelocation::Word, 0x10, 0x378 },
    { ModuleRelocation::Word, 0x14, 0x594 },
};

inline constexpr ModuleImage Module =
{
    ModuleCode, sizeof(ModuleCode), ModuleRelocations, uint32_t(std::size(ModuleRelocations)),
    0xBA0, 0xBAF44871, 0x568, 0x18,
};
""",
}

# The injector revision the sample module (ModuleCode.h) was compiled with
DOLPHIN_INJECTOR_REVISION = '7c3378664ddf398df3944852d15047f14f46d8d0'


def emulator_settings():
    """The emulator plugin's settings description; add the plugin's settings to it."""
    import json
    description = {'format': 'asi-settings', 'version': '1.0',
                   'plugin': {'name': '@plugin.name', 'version': '1.0', 'priority': 100}, 'settings': []}
    return json.dumps(description, indent=2) + '\n'


def configure(cfg, target, language, game_module, disc_ids, crcs, base):
    cfg.update(target=target, language=language, game_module=game_module,
               disc_ids=disc_ids, crcs=crcs, base=base)
    if target == 'windows':
        return cfg
    if target == 'dolphin':
        # A native x64 plugin; the submodules hold the helpers the build needs
        cfg.update(run_git_sm=True, steam_app_id='', game_exe=cfg['game_exe'] or 'Dolphin.exe')
        cfg['tokens'].update(ARCHITECTURE='x64', MSBUILD_PLATFORM='x64', UAL_TAG='x64-latest', UAL_FILENAME='version-x64.zip',
            EMULATOR_ENV_KEY='DOLPHIN_DIR',
            DOLPHIN_DISC_IDS=', '.join('"' + value + '"' for value in re.split(r'[,\s]+', disc_ids.strip()) if value))
        return cfg
    psp = target == 'psp'
    sdk = 'pspsdk' if psp else 'ps2sdk'
    cfg.update(submodules=[dict(name=sdk, path='external/' + sdk,
               url='https://github.com/ThirteenAG/' + sdk),
               dict(name='injector', path='external/injector', url='https://github.com/ThirteenAG/injector')], run_git_sm=True,
               enable_signing=False, has_embpdb=False, steam_app_id='')
    name = cfg['tokens']['PROJECT_NAME']
    cfg['tokens'].update(MSBUILD_PLATFORM='PSP' if psp else 'PS2', OUTPUT_KIND='Makefile',
        TARGET_EXTENSION='.prx' if psp else '.elf', PLUGIN_LANGUAGE=language,
        TARGET_PROFILE='PPSSPP' if psp else 'PCSX2F', HELPER_PLATFORM='psp' if psp else 'ps2',
        PLUGIN_SUBDIR='memstick/PSP/PLUGINS/' + name if psp else 'PLUGINS',
        EMULATOR_ENV_KEY='PPSSPP_DIR' if psp else 'PCSX2F_DIR',
        EMULATOR_EXE=cfg['game_exe'] or ('PPSSPPWindows64.exe' if psp else 'pcsx2-qtx64.exe'),
        SDK_WRAPPER='external/' + sdk + '/plugins/build-module.ps1',
        PSP_MODULE_NAME=name[:27], PSP_GAME_MODULE=game_module,
        PS2_CRCS=', '.join('(int)0x' + crc.removeprefix('0x') for crc in re.split(r'[,\s]+', crcs.strip()) if crc),
        PACKAGE_EXCLUDES='-xr!*.elf' if psp else '')
    return cfg


def validate(cfg):
    errors = []
    if cfg['target'] == 'psp':
        if not re.fullmatch(r'[A-Za-z0-9_.-]{1,27}', cfg['game_module']):
            errors.append('Enter the internal PSP game module name (up to 27 characters).')
        ids = re.split(r'[,\s]+', cfg['disc_ids'].strip())
        if not ids or any(not re.fullmatch(r'[A-Z]{4}[0-9]{5}', value) for value in ids):
            errors.append('Enter PSP disc IDs such as ULUS10041, separated by commas.')
    if cfg['target'] == 'pcsx2':
        crcs = re.split(r'[,\s]+', cfg['crcs'].strip())
        if not crcs or any(not re.fullmatch(r'(?:0x)?[A-Fa-f0-9]{8}', value) or int(value, 16) == 0 for value in crcs):
            errors.append('Enter nonzero eight-digit PS2 game CRCs, separated by commas.')
    if cfg['target'] == 'dolphin':
        ids = re.split(r'[,\s]+', cfg['disc_ids'].strip())
        if not ids or any(not re.fullmatch(r'[A-Z0-9]{6}', value) for value in ids):
            errors.append('Enter GameCube disc IDs such as GCDE08, separated by commas.')
        names = {sm['name'] for sm in cfg['submodules']}
        if 'plugin-sdk' in names:
            errors.append('plugin-sdk is for Windows games, not for Dolphin plugins.')
    return errors


def initialize_submodules(root, cfg, run_git, emit):
    for sm in cfg['submodules']:
        ok, out = run_git(['ls-files', '--stage', '--', sm['path']], root)
        if not ok:
            raise RuntimeError(out)
        if not out.startswith('160000 '):
            ok, out = run_git(['submodule', 'add', '--', sm['url'], sm['path']], root)
            if not ok:
                raise RuntimeError('Submodule registration failed: ' + out)
        ok, out = run_git(['submodule', 'update', '--init', '--recursive', '--', sm['path']], root)
        if not ok:
            raise RuntimeError('Submodule initialization failed: ' + out)
        emit('Submodule initialized: ' + sm['path'])
    if not (root / cfg['tokens']['SDK_WRAPPER']).is_file():
        raise RuntimeError('SDK submodule is missing its build wrapper.')
    if not (root / 'external/injector/include' / ('psp' if cfg['target'] == 'psp' else 'ps2') / 'hooks.h').is_file():
        raise RuntimeError('Injector submodule lacks emulator helpers; update it to a compatible revision.')


def generate(root, cfg):
    tokens = cfg['tokens']
    target = cfg['target']
    helper_platform = 'psp' if target == 'psp' else 'ps2'
    files = {'licenses/EmulatorHelpers.txt': (root / 'external/injector/include' / helper_platform / 'LICENSE').read_text(encoding='utf-8')}
    if target == 'pcsx2':
        files['licenses/PS2SDK.txt'] = (root / 'external/ps2sdk/ps2sdk/LICENSE').read_text(encoding='utf-8')
    for key, text in TEMPLATES.items():
        platform, rel = key.split('/', 1)
        if platform not in ('emulator', target):
            continue
        if rel == 'source/main.c' and cfg['language'] == 'C++':
            rel = 'source/main.cpp'
        if cfg['language'] == 'C++' and key in CPP_TEMPLATES:
            text = CPP_TEMPLATES[key]
        if cfg['language'] == 'C++' and rel == 'source/main.cpp':
            if target == 'psp':
                text = text.replace('PSP_HEAP_SIZE_KB(256);', '// Hook storage is embedded in this PRX; no system heap is requested.')
                start = text.index('#ifdef __cplusplus\n// The SDK CRT')
                text = text[:start] + '''extern "C" int module_start(SceSize args, void* argp)
{
    (void)args; (void)argp;
    return StartPlugin();
}
'''
                text = text.replace('static void Init(void)', 'static psp_hook_guest hookGuest{};\n\nstatic int Init(void)')
                text = text.replace('    // Add game-version-checked MIPS patches here; validate every pattern match.\n    // Flush caches after writing instructions.\n    sceKernelDcacheWritebackAll();\n    sceKernelIcacheClearAll();', '    psp_hook_backend backend{};\n    if (psp_hook_guest_backend(&backend, &hookGuest, psp_mem_storage_begin(), psp_mem_storage_size(),\n                               AllocMemBlock, FreeMemBlock) != PSP_HOOK_OK) return -1;\n    if (injector::Initialize(backend, [](psp_hook_status status) {\n#if (defined(DEBUG) || defined(_DEBUG)) && !defined(NDEBUG)\n        logger.WriteF("Hook installation failed: %u", (unsigned)status);\n#else\n        (void)status;\n#endif\n    }) != PSP_HOOK_OK) return -1;\n    // Resolve supported game patterns, then use injector::MakeCALL/WriteMemory\n    // or safetymips::create_inline/create_mid with SafetyMipsContext& callbacks.\n    // Keep owning SafetyMips handles alive after Init returns.\n    return injector::FlushCaches() == PSP_HOOK_OK ? 0 : -1;')
                text = text.replace('            injector.SetGameBaseAddress(info.text_addr, info.text_size);\n', '')
                text = text.replace('        } else if (strcmp(info.name, MODULE_NAME) == 0) {\n            injector.SetModuleBaseAddress(info.text_addr, info.text_size);', '')
                text = text.replace('    if (found) Init();', '    if (found) return Init();')
            else:
                text = text.replace('void init(void)', 'void init(void)')
                text = text.replace("    // Identify the supported executable and configure pattern scan bounds before\n    // installing game-specific MIPS patches. Do not reuse another game's addresses.", '    static pcsx2_hook_guest hookGuest{};\n    pcsx2_hook_backend backend{};\n    if (pcsx2_hook_guest_backend(&backend, &hookGuest, PCSX2FContext, malloc, free) != PCSX2_HOOK_OK) return;\n    if (injector::Initialize(backend, [](pcsx2_hook_status status) {\n        logger.WriteF("Hook installation failed: %u", (unsigned)status);\n    }) != PCSX2_HOOK_OK) return;\n    // Resolve supported game patterns, then use injector::MakeCALL/WriteMemory\n    // or safetymips::create_inline/create_mid with SafetyMipsContext& callbacks.\n    // Keep owning SafetyMips handles alive after init returns.\n    injector::FlushCaches();')
        files[rel] = text
    readme = files['readme.md'].replace('source/main.c', 'source/main.cpp' if cfg['language'] == 'C++' else 'source/main.c')
    if target == 'psp' and cfg['language'] == 'C++':
        readme = readme.replace('For PSP, enable plugins in PPSSPP.',
            'The minimal PSP C++ runtime runs constructors before `module_start` and\n'
            'keeps destructor registrations bounded inside the PRX. Hook storage is\n'
            'embedded; this starter requests no system heap.\n\nFor PSP, enable plugins in PPSSPP.')
    if target == 'pcsx2' and cfg['language'] == 'C++':
        readme = readme.replace('Record signatures, game builds and patch evidence in `docs/research/`.',
            'Native PS2 games may use the SGI argument/register ABI. Use\n'
            '`injector::GameFunction`, `injector::GameCallback` and\n'
            '`safetymips::create_inline_game` for those boundaries; ordinary SDK calls\n'
            'use the standard frontends. See `ps2/game_abi.hpp`.\n'
            'Record signatures, game builds and patch evidence in `docs/research/`.')
    import json
    sources = sorted(rel.removeprefix('source/') for rel in files if rel.startswith('source/') and rel.endswith(('.c', '.cpp')))
    helpers = ['patterns', 'inireader', 'log', 'memalloc', 'rini']
    if cfg['language'] != 'C++':
        helpers = ['injector', 'patterns', 'inireader', 'log', 'memalloc', 'mips', 'rini']
    sources += ['../external/injector/include/' + helper_platform + '/' + name + '.c' for name in helpers]
    module = dict(sources=sources, includes=['../external/injector/include'], output='../data/' + tokens['PLUGIN_SUBDIR'] + '/' + tokens['PROJECT_NAME'] + tokens['TARGET_EXTENSION'])
    if target == 'psp':
        module.update(exports='exports.exp', startup='module_start',
                      defines=['PSP_HOOK_RAM_END=0x0DD00000', 'PSP_GAME_ABI_COMPAT'],
                      libraries=['-lpspsystemctrl_user', '-lm'],
                      c_flags=['-O2', '-Os', '-G0', '-Wall', '-fno-strict-aliasing', '-fshort-wchar', '-fno-pic', '-mno-check-zero-division', '-mpreferred-stack-boundary=4', '-fpack-struct=16'],
                      cxx_flags=['-std=gnu++17', '-fno-exceptions', '-fno-rtti'])
    if target == 'psp' and cfg['language'] == 'C++':
        module['defines'].append('MEM_CUSTOM_TOTAL_SIZE=16384')
    if target == 'pcsx2':
        # Mid-hook callbacks must not introduce EE scalar-ACC operations.
        module.update(c_flags=['-ffp-contract=off'], cxx_flags=['-ffp-contract=off'])
    files['source/module.json'] = json.dumps(module, indent=2) + '\n'
    files['readme.md'] = readme
    files['source/settings.json'] = emulator_settings()
    if target == 'psp':
        files['data/' + tokens['PLUGIN_SUBDIR'] + '/plugin.ini'] = '[options]\ntype = prx\nfilename = {{PROJECT_NAME}}.prx\nversion = 1\nmemory = 93\n\n[games]\n' + ''.join(value + ' = true\n' for value in re.split(r'[,\s]+', cfg['disc_ids'].strip()))
    # Remove only the known native starter, never arbitrary user source files.
    for rel in ['source/dllmain.cpp', 'source/common.hxx', 'source/common.ixx', 'source/FixSettings.hpp',
                'source/resources/VersionInfo.h', 'source/resources/Versioninfo.rc', 'source/resources/Settings.rc',
                'data/plugins/.gitkeep']:
        (root / rel).unlink(missing_ok=True)
    for rel in ['source/resources', 'data/plugins']:
        folder = root / rel
        if folder.is_dir() and not any(folder.iterdir()):
            folder.rmdir()
    (root / 'data' / tokens['PLUGIN_SUBDIR']).mkdir(parents=True, exist_ok=True)
    for rel, text in files.items():
        for key, value in tokens.items():
            text = text.replace('{{' + key + '}}', value)
        dest = root / rel
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_text(text, encoding='utf-8')
    workflow = root / '.github/workflows/msvc.yml'
    text = workflow.read_text(encoding='utf-8')
    text = re.sub(r'    - name: Download Ultimate ASI Loader\n.*?(?=    - name: Pack binaries)', '', text, flags=re.S)
    workflow.write_text(text, encoding='utf-8')


def dolphin_injector(cfg):
    sm = next((sm for sm in cfg['submodules'] if sm['name'] == 'injector'), None)
    return sm['path'].replace('\\', '/').rstrip('/') if sm else 'external/injector'


def generate_dolphin(root, cfg, run_git, emit):
    """Turns the native starter into a Dolphin plugin. Runs after the native setup of premake5.lua."""
    import json
    import subprocess
    tokens = cfg['tokens']
    injector = dolphin_injector(cfg)
    if not (root / injector / 'include/dolphin/plugin.h').is_file():
        raise RuntimeError('The injector submodule has no Dolphin helpers; update it to a newer revision.')
    for rel, text in DOLPHIN_TEMPLATES.items():
        for key, value in tokens.items():
            text = text.replace('{{' + key + '}}', value)
        dest = root / rel
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_text(text, encoding='utf-8')

    # The example setting; dolphin/plugin.h reads MAIN.SkipIntro, MAIN.DoorSkip, MAIN.UnthrottleEmuDuringDoorSkip and
    # MAIN.LightSyncRGB, a setting the description doesn't have is off
    settings = {'format': 'asi-settings', 'version': '1.0', 'plugin': {'name': '@plugin.name', 'priority': 100},
                'settings': [{'id': 'MAIN.SkipIntro', 'type': 'bool', 'default': 1, 'label': '@SkipIntro',
                              'description': '@SkipIntro.description', 'apply': 'live',
                              'presets': {'vanilla': 0, 'recommended': 1, 'enhanced': 1}}]}
    (root / 'source/settings.json').write_text(json.dumps(settings, indent=2) + '\n', encoding='utf-8')
    text_file = root / 'text/en.json'
    texts = json.loads(text_file.read_text(encoding='utf-8'))
    texts.update({'SkipIntro': 'Skip intro', 'SkipIntro.description': 'Skips the logo and the title movie at start-up.'})
    text_file.write_text(json.dumps(texts, indent=2, ensure_ascii=False) + '\n', encoding='utf-8')

    lua = root / 'premake5.lua'
    text = lua.read_text(encoding='utf-8')
    at = text.index('   -- Set GAME_DIR in .env')
    block = '\n'.join([
        '   -- Dolphin: dolphin.h finds Dolphin\'s speed limit flag with kananlib, from the injector submodule',
        '   defines { "BDDISASM_HAS_MEMSET", "BDDISASM_HAS_VSNPRINTF" }',
        f'   files {{ "{injector}/kananlib/include/utility/**.hpp", "{injector}/kananlib/src/**.cpp" }}',
        f'   files {{ "{injector}/bddisasm/bddisasm/*.c", "{injector}/bddisasm/bdshemu/*.c" }}',
        f'   includedirs {{ "{injector}/kananlib/include", "{injector}/bddisasm/inc", "{injector}/bddisasm/bddisasm/include" }}',
        f'   files {{ "{injector}/include/dolphin/*.h", "{injector}/include/dolphin/*.hpp", "{injector}/include/dolphin/module/*.h", "{injector}/include/dolphin/module/*.hpp" }}',
        '   -- The module for the GameCube\'s processor is checked in compiled (source/module/ModuleCode.h). After a change of',
        f'   -- its sources, run {injector}/include/dolphin/module/build-module.ps1 with this -Source and -Output, without -Check.',
        '   filter "files:source/module/**.cpp"',
        '      buildaction "None"',
        '   filter {}',
        f'   prebuildcommands {{ \'powershell -NoProfile -ExecutionPolicy Bypass -File "\' .. path.getabsolute("{injector}/include/dolphin/module/build-module.ps1") .. \'" -Source "\' .. path.getabsolute("source/module/Module.cpp") .. \'" -Output "\' .. path.getabsolute("source/module/ModuleCode.h") .. \'" -Check\' }}',
        '', ''])
    tail = text[at:].replace('-- Set GAME_DIR in .env for local deployment; supply the game executable to debug it.',
                             '-- Set DOLPHIN_DIR in .env to deploy builds and to start Dolphin from Visual Studio.', 1)
    text = text[:at] + block + tail.replace('setpaths("GAME_DIR",', 'setpaths("DOLPHIN_DIR",', 1)
    lua.write_text(text, encoding='utf-8')

    readme = root / 'readme.md'
    text = readme.read_text(encoding='utf-8')
    for old, new in [
        ('> A fix/enhancement mod for [Game Name].', '> A fix/enhancement mod for [Game Name] (GameCube) in the Dolphin emulator, Windows x64.'),
        ('2. Extract the archive into the game root directory.\n3. Launch the game.',
         '2. Extract the archive into the Dolphin folder, next to `Dolphin.exe`. It contains the ASI loader\n'
         '   (`version.dll`) and the plugin.\n3. Start the game in Dolphin.'),
        ('GAME_DIR=C:/Games/GameName', 'DOLPHIN_DIR=C:/Emulators/Dolphin'),
        ('To launch the game from Visual Studio', 'To start Dolphin from Visual Studio'),
        ('setpaths("GAME_DIR", "Game.exe", "plugins/")', 'setpaths("DOLPHIN_DIR", "Dolphin.exe", "plugins/")'),
        ('GAME_DIR', 'DOLPHIN_DIR'),
        ('## Contributing',
         '## GameCube module\n\n'
         'The plugin puts a small module into the running game: `source/module/Module.cpp`, compiled for the\n'
         'GameCube\'s processor into `source/module/ModuleCode.h`. The compiled header is checked in, so builds need\n'
         'no extra compiler. After changing the module, compile it again as described in\n'
         '[contributing.md](contributing.md#dolphin-gamecube-setup).\n\n## Contributing'),
    ]:
        text = text.replace(old, new)
    readme.write_text(text, encoding='utf-8')

    # The checked-in module must match the module sources of the injector submodule. If they have changed since the
    # sample was compiled, the submodule is checked out at the revision the sample was compiled with.
    def module_current():
        result = subprocess.run(['powershell', '-NoProfile', '-ExecutionPolicy', 'Bypass', '-File',
                                 str(root / injector / 'include/dolphin/module/build-module.ps1'),
                                 '-Source', str(root / 'source/module/Module.cpp'),
                                 '-Output', str(root / 'source/module/ModuleCode.h'), '-Check'],
                                capture_output=True, text=True)
        return result.returncode == 0
    if not module_current():
        emit('Injector module sources differ from the sample module; checking out ' + DOLPHIN_INJECTOR_REVISION[:7])
        for args in (['-C', str(root / injector), 'checkout', '--quiet', DOLPHIN_INJECTOR_REVISION],
                     ['-C', str(root / injector), 'submodule', 'update', '--init', '--recursive']):
            ok, out = run_git(args, root)
            if not ok:
                raise RuntimeError('Could not check out the injector revision of the sample module: ' + out)
        if not module_current():
            raise RuntimeError('The sample module does not match the injector submodule.')
    emit('Dolphin plugin sources written')