# Colorful Cut-ins (Upscaled) — v1.1.1

**Credits:** Original mod by **chazg** · Upscaling, VP9 remastering, full cast additions, True 4K ManaMovie support & compatibility updates by **J1gno**

## What's New in v1.1.1 — Stability & Compatibility Hotfix
- **Fixed Startup Crash ("Unknown Hard Error") & Mod Runtime Compatibility:**
  - Upgraded plugin target to **`.NET 8.0`** (matching modern Reloaded-II and companion mods like **Colorful Armbands** `p3rpc.colorfularmbands`) and switched to the official `UnrealEssentials.Interfaces 1.0.0` NuGet package metadata so shared controller loading never mismatches across mods.
  - Hardened startup in `Mod.cs` and `Configurable.cs`: implemented `IMod` directly, added top-level `try/catch` guards, stopped unconditionally rewriting `Config.json` on every game launch, and guarded `FileSystemWatcher` against file locks/OneDrive/antivirus interference during Denuvo startup.
  - Cleared unused `ModR2RManagedDll32`/`ModR2RManagedDll64` entries in `ModConfig.json`.
- **Verified Compatible with Colorful Armbands (`p3rpc.colorfularmbands`) & Femc Reloaded Project (`p3rpc.femc`):** Zero asset overlaps with Colorful Armbands; automatic Makoto/Theodore skipping with FEMC Reloaded Project.

## v1.1.0
- Automatic **Femc Reloaded Project (`p3rpc.femc`)** and Theodore compatibility (load-order independent).
- Moved Makoto, Fuuka, Chidori, and Joker from `UnrealEssentials/` into toggleable `morbius/` folders under **Configure Mod**.

## v1.0.0
- 100% battle cut-in coverage (18/18 characters · 45 `.usm` videos across Base Game + Episode Aigis DLC) in both **1080p Supersampled** and **True 4K (`4096×2048`)** builds.
