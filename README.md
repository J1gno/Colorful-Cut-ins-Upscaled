# Colorful Cut-ins -Reload- (Upscaled)

Source scripts, Reloaded-II mod configs, and packaging pipeline for **Colorful Cut-ins (Upscaled)** for *Persona 3 Reload* (Base Game + Episode Aigis / The Answer DLC).

- **GameBanana Release Page:** https://gamebanana.com/mods/749432
- **Original Mod Credit:** [Colorful Cut-ins by chazg](https://gamebanana.com/mods/502144)
- **Authors:** `chazg` (original mod & Reloaded-II plugin), `J1gno` (upscaling, VP9 remastering, vanilla cast coverage, and True 4K `ManaMovie` support)

---

## Overview

This repository contains the reproducible Python tooling used to remaster **all 45 battle cut-in `.usm` videos (18/18 characters — 100% of Base Game + Episode Aigis DLC)**:

- **41 Colorful Cut-ins** from the original mod (replacing 38 legacy MPEG-1 streams and 3 low-bitrate VP9 streams)
- **4 additional vanilla cut-ins** managed via plugin toggles (`morbius/{Makoto,Fuuka,Chidori,Joker}`):
  - **Makoto Yuki (`PC0001`)** *(automatically skipped when Femc Reloaded Project `p3rpc.femc` is active)*
  - **Fuuka (`PC0006`)**
  - **Chidori (`PC0213`)**
  - **Joker (`PC0251`, Episode Aigis)**

### Femc Reloaded Project Compatibility (`v1.1.0`)
- Automatically detects [Femc Reloaded Project](https://gamebanana.com/mods/625953) (`p3rpc.femc`) via `IModLoader` regardless of Reloaded-II mod load order.
- Automatically skips mounting `morbius/Makoto` (including 4K `PC0001` `ManaMovie` assets) so Kotone's custom cut-ins stay intact and properly centered in both 1080p and True 4K builds.
- Reads `p3rpc.femc`'s `Config.json` (`TheodorefromAlvinandTheChipmunks`) and automatically skips `morbius/Elizabeth` when Theodore is enabled in FEMC.

### Release Variants
1. **Colorful Cut-ins (Upscaled)** *(Recommended for 1080p)* — Real-ESRGAN 2×/4× upscaled to `4096×2048`, then Lanczos supersampled + lightly sharpened back to native P3R bounds (`2048×1024`, `1024×512` for Fuuka) in high-bitrate VP9 (`CRF 14`).
2. **Colorful Cut-ins (Upscaled - 4K)** *(Recommended for 1440p / 4K)* — Native `4096×2048` VP9 streams paired with patched UE 4.27 Zen `FileManaMovie` and `PlatformManaMovie` `.uasset` files (`TextureDimensions` & `DisplayDimensions` updated to `[4096, 2048]`) so cut-ins render centered in-game instead of cropping to the top-left quadrant.

---

## Repository Structure

| File | Purpose |
| :--- | :--- |
| `src/p3rpc.ui.colorfulcutins/` | Reloaded-II C# plugin with per-character toggles and automatic `p3rpc.femc` / Theodore compatibility |
| `upscale_images.py` | Minimal Real-ESRGAN (`realesrgan-x4plus-anime`) static image upscaler preserving folder paths and alpha channels |
| `process_morbius_assets.py` | GPU+CPU pipelined `.usm` demux → Real-ESRGAN (`realesr-animevideov3`) 2× → VP9 `.ivf` → WannaCRI `.usm` + safe `.uasset` staging |
| `supersample_usm_2048.py` | Multi-threaded Lanczos 2× supersampling + luma micro-sharpening to native `2048×1024` high-bitrate VP9 (`CRF 14`) |
| `build_true_4k_cutins.py` | Extracts base `FileManaMovie` / `PlatformManaMovie` assets via `retoc`, patches dimensions to `4096×2048` via `UAssetGUI`, repacks & round-trip verifies UE 4.27 Zen `.uasset`s |
| `add_mc_fuuka_and_rebuild_releases.py` | Extracts & upscales vanilla Makoto (`PC0001`) and Fuuka (`PC0006`), patches their 4K `ManaMovie` assets, and updates release folders |
| `add_chidori_joker_and_rebuild.py` | Extracts & upscales vanilla Chidori (`PC0213`) and Joker (`PC0251`) for 18/18 game coverage |
| `configs/ModConfig.1080p.json` | Reloaded-II `ModConfig.json` for the 1080p Supersampled release (GameBanana auto-update enabled) |
| `configs/ModConfig.4k.json` | Reloaded-II `ModConfig.json` for the True 4K release (GameBanana auto-update enabled) |
| `docs/CHANGELOG.md` | Release changelog |

---

## Prerequisites & Reproduction

Game assets (`.usm`, `.uasset`, `.pak`, `.utoc`, `.ucas`), third-party binaries, and packaged `.7z` archives are intentionally excluded from Git.

1. Install Python dependencies:
   ```bash
   pip install -r requirements.txt
   ```
2. Install required CLI tools:
   - `ffmpeg` and `ffprobe` on `PATH`
   - `realesrgan-ncnn-vulkan` (with `models/` weights) in `./tools/realesrgan/`
   - `retoc` in `./tools/retoc/` and `repak` in `./tools/repak/`
   - `UAssetGUI.exe` (point `UASSETGUI_EXE` to its path)
   - `Reloaded.Publisher.exe` (from Reloaded-II `Tools.zip`) to generate GameBanana `.7z` + `.ReleaseMetadata.json` auto-update packages
3. Configure environment variables for scripts that read your local *Persona 3 Reload* installation:
   ```powershell
   $env:P3R_PAKS = "C:\Program Files (x86)\Steam\steamapps\common\P3R\P3R\Content\Paks"
   $env:P3R_AES_KEY = "<your P3R AES key>"
   $env:UASSETGUI_EXE = "C:\path\to\UAssetGUI.exe"
   ```
4. Place the original mod's `morbius/` folder in the workspace root and run:
   ```bash
   python process_morbius_assets.py --verbose
   python supersample_usm_2048.py
   python build_true_4k_cutins.py
   python add_mc_fuuka_and_rebuild_releases.py
   python add_chidori_joker_and_rebuild.py
   ```
