# Contributing

## Development flow

1. Open an issue (bug/feature/performance) before major work.
2. Work in a topic branch.
3. Keep changes scoped and include reproduction steps where possible.

## Reverse-engineering notes

Do not leave findings only in chat logs.

- Put durable findings in `docs/research/`.
- Use one file per topic (pattern scans, class layouts, offsets, call flows).
- Include game version/build and evidence (addresses, signatures, traces, screenshots).
- Update notes when assumptions change.

Suggested filename format:

`docs/research/YYYY-MM-DD-<topic>.md`

## Code review checklist

- Works on target architecture (x86/x64).
- No pointer truncation (`DWORD` casts for addresses are not allowed on x64).
- Premake and CI stay in sync with selected settings.
- New dependencies are declared as submodules and wired in premake.

## PSP / PCSX2F setup

Run `python setup.py` and choose **PSP · .prx** or **PCSX2F · .elf** at the top, then choose C
or C++. Supply the PSP internal game module and disc IDs, or PS2 game CRCs.
PS2 bases are assigned at load time. The local game path is the emulator directory, stored in `.env`
as `PPSSPP_DIR` or `PCSX2F_DIR`.

Setup downloads only the selected platform's injection, pattern, INI and logging
helpers from a pinned WidescreenFixesPack GitHub revision. PS2 projects use the
updated SDK's `plugins/build-module.ps1` and shared module runtime; the SDK license is retained.
It preserves their licenses. No `template-assets` directory is needed. Internet
access and Git are required: setup always adds and initializes `external/pspsdk`
or `external/ps2sdk` as a real submodule, even if the Windows submodule checkbox
is unchecked. Download or SDK failures stop setup before template rewriting.
Generated CI checks out submodules recursively and invokes the same SDK build
through Visual Studio. It excludes Windows plugin-sdk and ASI Loader steps.

The generated `build-plugin.ps1` builds directly on Windows; `premake5.bat` creates
a Visual Studio Makefile project. PSP still requires a checkout path without
spaces because its SDK makefiles use unquoted paths. The PS2 builder supports
spaces and gives each output its own intermediate directory. PSP packages use the portable PPSSPP
`memstick/PSP/PLUGINS/<project>/` layout; PS2 packages use `PLUGINS/` and require
PCSX2F or a compatible PCSX2 Plugin Injector. Verify game IDs, CRCs, scan bounds
before adding patches. PS2 modules receive their base address dynamically.

C helpers retain C linkage in C++ projects. PSP C++ uses SDK CRT startup for the
heap and global constructors. PS2 uses the SDK guest module runtime, which
initializes its private heap and global constructors before calling `init`.
The starter disables exceptions and RTTI. Both languages produce guest MIPS
plugins, not host emulator graphics/input plugins.

Setup removes redundant `.gitkeep` files from populated project folders, while preserving
placeholders for empty folders and leaving submodule contents untouched.

## Contributor License Agreement

Before your first pull request can be merged, you need to agree to the Contributor License Agreement below. Opening a pull request, or otherwise submitting a contribution to this repository, means you accept it for that and every later contribution you submit.

This agreement is between you (the "Contributor") and ThirteenAG, the owner of the Fusion Fix projects (the "Owner"). It applies to every contribution you submit to any repository of the Fusion Fix projects: code, shaders, scripts, data, translations, documentation, images or anything else (a "Contribution").

1. **Copyright license.** You grant the Owner, and anyone the Owner licenses or distributes the project to, a perpetual, worldwide, non-exclusive, royalty-free, irrevocable copyright license to use, copy, modify, publish, distribute, sublicense and sell your Contributions and works based on them, and to license them under any terms the Owner chooses, including open-source, proprietary and commercial terms. You keep the copyright of your Contributions.

2. **Patent license.** You grant the Owner, and recipients of the project, a perpetual, worldwide, non-exclusive, royalty-free, irrevocable patent license to make, use, sell, offer to sell, import and otherwise transfer your Contributions, for any patent claims you can license that your Contributions alone, or combined with the project, would infringe.

3. **No withdrawal.** These licenses can't be revoked. A Contribution that has been accepted stays in the project and its history, and keeps being covered by this agreement, even if you stop contributing or ask for it to be removed later. The Owner may still remove a Contribution at his own discretion.

4. **Your right to contribute.** You confirm that each Contribution is your own original work, or that you have the right to submit it under this agreement (for example, code you received under a license that allows it, which you identify in the pull request together with its license). If your employer or anyone else has rights to your work, you confirm that they have allowed you to contribute it.

5. **Attribution and use.** The Owner may credit you, but isn't required to. The Owner isn't required to use any Contribution. The Owner may use Contributions in the projects, on the Fusion Fix website and services, in the FusionFixHub application, in builds and releases, and in projects funded by supporters.

6. **No warranty.** Your Contributions are provided as they are, without warranties of any kind, unless you agree otherwise in writing. You aren't expected to provide support for them.

7. **Contributions before this agreement.** If you contributed before this agreement was added, your earlier Contributions stay under the license they were submitted under. Contributing again after it was added means you accept it for your new Contributions.

If you don't agree, please don't submit a Contribution.
