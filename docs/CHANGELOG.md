# Colorful Cut-ins (Upscaled) — v1.1.0

**Credits:** Original mod by **chazg** · Upscaling, VP9 remastering, Makoto/Fuuka/Chidori/Joker additions, True 4K ManaMovie support & FEMC compatibility by **J1gno**

## What's New in v1.1.0 — Femc Reloaded Project Compatibility
- **Automatic Femc Reloaded Project (`p3rpc.femc`) Compatibility:** Automatically detects when **Femc Reloaded Project** is enabled (regardless of Reloaded-II mod load order) and skips mounting Makoto's cut-in (`PC0001`, including 4K `ManaMovie` assets) so Kotone's custom cut-ins display cleanly and stay centered.
- **Automatic Theodore Compatibility:** When `p3rpc.femc` is active with the **Theodore** option enabled, automatically skips Elizabeth's cut-in (`PC0202`) so Theodore's cut-in is preserved; if Theodore is disabled in FEMC, Elizabeth's upscaled cut-in still loads normally.
- **New Config Toggles in Reloaded-II:** Added individual toggles under **Configure Mod** for **Makoto**, **Fuuka**, **Chidori**, **Joker (Episode Aigis)**, and **Auto FEMC Reloaded Compatibility** (all enabled by default; existing color preferences are preserved).
- **No Unconditional Overrides:** Moved Makoto, Fuuka, Chidori, and Joker from `UnrealEssentials/` into plugin-managed `morbius/` folders so every single character can be toggled cleanly.

## v1.0.0
- 100% battle cut-in coverage (18/18 characters · 45 `.usm` videos across Base Game + Episode Aigis DLC).
- Real-ESRGAN (`realesr-animevideov3`) restoration and high-bitrate VP9 remastering in both **1080p Supersampled** and **True 4K (`4096×2048`)** builds.
