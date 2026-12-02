import json
import os
import shutil
import subprocess
import sys
import tempfile
import zipfile
from pathlib import Path
from PIL import Image
from wannacri.usm import OpMode, Usm
from wannacri.usm.media.video import Vp9

P3R_PAKS = Path(
    os.environ.get("P3R_PAKS", r"C:\Program Files (x86)\Steam\steamapps\common\P3R\P3R\Content\Paks")
)
AES_KEY = os.environ.get("P3R_AES_KEY", "")
RETOC_EXE = Path(os.environ.get("RETOC_EXE", "./tools/retoc/retoc.exe")).resolve()
UASSETGUI_EXE = Path(os.environ.get("UASSETGUI_EXE", "./tools/UAssetGUI.exe")).resolve()
REALESRGAN_EXE = Path("./tools/realesrgan/realesrgan-ncnn-vulkan.exe").resolve()
MODELS_DIR = Path("./tools/realesrgan/models").resolve()

VANILLA_EXTRA = Path("./upscaled_work/vanilla_extra")
EXTRA_OUT_4K = Path("./upscaled_work/extra_4k")
EXTRA_OUT_SS = Path("./upscaled_work/extra_ss")
REL_ROOT = Path("./release_gamebanana")
BANNER_JPG = Path(os.environ.get("BANNER_IMAGE", "./colorful cutins reload.png"))

MODCONFIG_BASE = {
    "ModId": "p3rpc.ui.colorfulcutins",
    "ModName": "",
    "ModAuthor": "chazg, J1gno",
    "ModVersion": "1.3.0",
    "ModDescription": "",
    "ModDll": "p3rpc.ui.colorfulcutins.dll",
    "ModIcon": "colorful cutins reload.png",
    "ModR2RManagedDll32": "x86/p3rpc.colorfulcutins.dll",
    "ModR2RManagedDll64": "x64/p3rpc.colorfulcutins.dll",
    "ModNativeDll32": "",
    "ModNativeDll64": "",
    "Tags": [],
    "CanUnload": False,
    "HasExports": False,
    "IsLibrary": False,
    "ReleaseMetadataFileName": "p3rpc.ui.colorfulcutins.ReleaseMetadata.json",
    "PluginData": {
        "GitHubDependencies": {
            "IdToConfigMap": {
                "reloaded.sharedlib.hooks": {
                    "Config": {
                        "UserName": "Sewer56",
                        "RepositoryName": "Reloaded.SharedLib.Hooks.ReloadedII",
                        "UseReleaseTag": True,
                        "AssetFileName": "reloaded.sharedlib.hooks.zip",
                    },
                    "ReleaseMetadataName": "Sewer56.Update.ReleaseMetadata.json",
                },
                "UnrealEssentials": {
                    "Config": {
                        "UserName": "AnimatedSwine37",
                        "RepositoryName": "UnrealEssentials",
                        "UseReleaseTag": False,
                        "AssetFileName": "Mod.zip",
                    },
                    "ReleaseMetadataName": "UnrealEssentials.ReleaseMetadata.json",
                },
                "Reloaded.Memory.SigScan.ReloadedII": {
                    "Config": {
                        "UserName": "Reloaded-Project",
                        "RepositoryName": "Reloaded.Memory.SigScan",
                        "UseReleaseTag": False,
                        "AssetFileName": "Mod.zip",
                    },
                    "ReleaseMetadataName": "Reloaded.Memory.SigScan.ReloadedII.ReleaseMetadata.json",
                },
                "UTOC.Stream.Emulator": {
                    "Config": {
                        "UserName": "AnimatedSwine37",
                        "RepositoryName": "UnrealEssentials",
                        "UseReleaseTag": False,
                        "AssetFileName": "Mod.zip",
                    },
                    "ReleaseMetadataName": "UTOC.Stream.Emulator.ReleaseMetadata.json",
                },
                "reloaded.universal.fileemulationframework": {
                    "Config": {
                        "UserName": "Sewer56",
                        "RepositoryName": "FileEmulationFramework",
                        "UseReleaseTag": False,
                        "AssetFileName": "Mod.zip",
                    },
                    "ReleaseMetadataName": "Reloaded.Universal.FileEmulationFramework.ReleaseMetadata.json",
                },
            }
        }
    },
    "IsUniversalMod": False,
    "ModDependencies": ["reloaded.sharedlib.hooks", "UnrealEssentials"],
    "OptionalDependencies": [],
    "SupportedAppId": ["p3r.exe"],
    "ProjectUrl": "",
}


def mux_vp9_usm(ivf_path: Path, dst_usm: Path, ffprobe_path: str | None) -> None:
    vid = Vp9(str(ivf_path), ffprobe_path=ffprobe_path)
    out_usm = Usm(videos=[vid], version=vid.crid_page["fmtver"].val)
    dst_usm.parent.mkdir(parents=True, exist_ok=True)
    with open(dst_usm, "wb") as f:
        for pkt in out_usm.stream(OpMode.NONE, encoding="shift-jis"):
            f.write(pkt)


def upscale_extra_usm(
    rel: Path, scale: str, ss_w: int, ss_h: int, ffprobe_path: str | None
) -> tuple[Path, Path]:
    src = VANILLA_EXTRA / rel
    out_4k = EXTRA_OUT_4K / rel
    out_ss = EXTRA_OUT_SS / rel

    u = Usm.open(str(src), encoding="shift-jis")
    hd = u.videos[0]._header_page
    fps_n = int(hd["framerate_n"].val)
    fps_d = int(hd["framerate_d"].val)

    with tempfile.TemporaryDirectory(prefix="extra_up_") as td:
        tdp = Path(td)
        demux_dir = tdp / "demux"
        frames_in = tdp / "frames_in"
        frames_out = tdp / "frames_out"
        demux_dir.mkdir()
        frames_in.mkdir()
        frames_out.mkdir()

        u.demux(str(demux_dir), save_video=True, save_audio=False, save_alpha=False)
        raw = next(p for p in demux_dir.rglob("*") if p.is_file())
        raw_bin = tdp / "in.bin"
        raw.replace(raw_bin)

        subprocess.run(
            [
                "ffmpeg", "-v", "error", "-y",
                "-i", str(raw_bin),
                "-fps_mode", "passthrough",
                str(frames_in / "f_%04d.png"),
            ],
            check=True,
        )

        subprocess.run(
            [
                str(REALESRGAN_EXE),
                "-i", str(frames_in),
                "-o", str(frames_out),
                "-n", "realesr-animevideov3",
                "-s", scale,
                "-m", str(MODELS_DIR),
                "-j", "2:2:2",
                "-f", "png",
            ],
            check=True,
        )

        # 1) True 4K (4096x2048) VP9 .usm
        ivf_4k = tdp / f"{src.stem}.ivf"
        subprocess.run(
            [
                "ffmpeg", "-v", "error", "-y",
                "-framerate", f"{fps_n}/{fps_d}",
                "-i", str(frames_out / "f_%04d.png"),
                "-c:v", "libvpx-vp9", "-pix_fmt", "yuv420p",
                "-crf", "18", "-b:v", "0", "-deadline", "good", "-cpu-used", "4",
                "-tile-columns", "2", "-row-mt", "1", "-threads", "0", "-g", "30",
                "-f", "ivf", str(ivf_4k),
            ],
            check=True,
        )
        mux_vp9_usm(ivf_4k, out_4k, ffprobe_path)

        # 2) Supersampled native-bounds VP9 .usm (2048x1024 for PC0001, 1024x512 for PC0006)
        ivf_ss = tdp / f"{src.stem}_ss.ivf"
        subprocess.run(
            [
                "ffmpeg", "-v", "error", "-y",
                "-framerate", f"{fps_n}/{fps_d}",
                "-i", str(frames_out / "f_%04d.png"),
                "-vf", f"scale={ss_w}:{ss_h}:flags=lanczos+accurate_rnd+full_chroma_int,unsharp=3:3:0.35:3:3:0.0",
                "-c:v", "libvpx-vp9", "-pix_fmt", "yuv420p",
                "-crf", "14", "-b:v", "0", "-deadline", "good", "-cpu-used", "3",
                "-tile-columns", "1", "-row-mt", "1", "-threads", "0", "-g", "30",
                "-f", "ivf", str(ivf_ss),
            ],
            check=True,
        )
        # Rename stem back to match original filename in CRID header
        ivf_ss_named = tdp / "ss_named" / f"{src.stem}.ivf"
        ivf_ss_named.parent.mkdir()
        ivf_ss.replace(ivf_ss_named)
        mux_vp9_usm(ivf_ss_named, out_ss, ffprobe_path)

    return out_4k, out_ss


def patch_mana_assets_4k(out_dir: Path) -> int:
    def patch_dims(obj) -> int:
        c = 0
        if isinstance(obj, dict):
            if (
                obj.get("$type", "").startswith("UAssetAPI.PropertyTypes.Structs.IntPointPropertyData")
                and obj.get("Name") in ("TextureDimensions", "DisplayDimensions")
                and isinstance(obj.get("Value"), list)
                and len(obj["Value"]) == 2
            ):
                obj["Value"] = [4096, 2048]
                c += 1
            for v in obj.values():
                c += patch_dims(v)
        elif isinstance(obj, list):
            for x in obj:
                c += patch_dims(x)
        return c

    def collect_dims(obj, out: list) -> None:
        if isinstance(obj, dict):
            if (
                obj.get("$type", "").startswith("UAssetAPI.PropertyTypes.Structs.IntPointPropertyData")
                and obj.get("Name") in ("TextureDimensions", "DisplayDimensions")
                and isinstance(obj.get("Value"), list)
            ):
                out.append((obj["Name"], obj["Value"]))
            for v in obj.values():
                collect_dims(v, out)
        elif isinstance(obj, list):
            for x in obj:
                collect_dims(x, out)

    with tempfile.TemporaryDirectory(prefix="mana_extra_") as td:
        tdp = Path(td)
        leg_raw = tdp / "leg_raw"
        leg_edit = tdp / "leg_edit"
        zen_dir = tdp / "zen_dir"
        zen_unpacked = tdp / "zen_unpacked"
        ver_leg = tdp / "ver_leg"

        for flt in ("MS_Btl_Cutin_PC0001_VP9", "PlatformManaMovie_MS_Btl_Cutin_PC0001",
                    "MS_Btl_Cutin_PC0006_VP9", "PlatformManaMovie_MS_Btl_Cutin_PC0006"):
            subprocess.run(
                [str(RETOC_EXE), "--aes-key", AES_KEY, "to-legacy", str(P3R_PAKS), str(leg_raw), "--filter", flt],
                capture_output=True, text=True, check=True,
            )

        rels = sorted(p.relative_to(leg_raw) for p in leg_raw.rglob("*.uasset"))
        if len(rels) != 4:
            raise RuntimeError(f"Expected 4 ManaMovie uassets for PC0001+PC0006, got {len(rels)}")

        for i, rel in enumerate(rels):
            jp = tdp / f"edit_{i}.json"
            subprocess.run([str(UASSETGUI_EXE), "tojson", str(leg_raw / rel), str(jp), "VER_UE4_27"], check=True)
            data = json.loads(jp.read_text(encoding="utf-8"))
            ch = patch_dims(data)
            if ch != 2:
                raise RuntimeError(f"Expected 2 edits in {rel}, got {ch}")
            jp.write_text(json.dumps(data), encoding="utf-8")
            dst_u = leg_edit / rel
            dst_u.parent.mkdir(parents=True, exist_ok=True)
            subprocess.run([str(UASSETGUI_EXE), "fromjson", str(jp), str(dst_u)], check=True)

        zen_dir.mkdir()
        shutil.copy2(P3R_PAKS / "global.utoc", zen_dir / "global.utoc")
        shutil.copy2(P3R_PAKS / "global.ucas", zen_dir / "global.ucas")
        zen_utoc = zen_dir / "extra_4k_P.utoc"
        subprocess.run([str(RETOC_EXE), "to-zen", "--version", "UE4_27", str(leg_edit), str(zen_utoc)], check=True)
        subprocess.run([str(RETOC_EXE), "unpack", str(zen_utoc), str(zen_unpacked)], check=True)
        subprocess.run([str(RETOC_EXE), "to-legacy", str(zen_dir), str(ver_leg)], check=True)

        for i, rel in enumerate(rels):
            vj = tdp / f"ver_{i}.json"
            subprocess.run([str(UASSETGUI_EXE), "tojson", str(ver_leg / rel), str(vj), "VER_UE4_27"], check=True)
            dims = []
            collect_dims(json.loads(vj.read_text(encoding="utf-8")), dims)
            if len(dims) != 2 or any(v != [4096, 2048] for _, v in dims):
                raise RuntimeError(f"Verification failed for {rel}: {dims}")
            dst = out_dir / rel
            dst.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(zen_unpacked / rel, dst)

    return len(rels)


def write_banner_assets(folder: Path) -> None:
    im = Image.open(BANNER_JPG).convert("RGB")
    # Save full 1920x1200 PNG as ModIcon (matches original colorful cutins reload.png dimensions)
    icon = im.resize((1920, 1200), Image.LANCZOS)
    icon.save(folder / "colorful cutins reload.png", "PNG")
    # Save 256x256 square Preview.png (center-fitted on dark background to avoid clipping text)
    prev = Image.new("RGBA", (256, 256), (10, 12, 22, 255))
    fit = im.resize((256, int(round(256 * im.height / im.width))), Image.LANCZOS).convert("RGBA")
    prev.paste(fit, (0, (256 - fit.height) // 2))
    prev.save(folder / "Preview.png", "PNG")


def rebuild_zip(folder: Path, zip_path: Path) -> tuple[float, int, str | None]:
    if zip_path.exists():
        zip_path.unlink()
    with zipfile.ZipFile(zip_path, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=6) as z:
        for p in sorted(folder.rglob("*")):
            if p.is_file():
                z.write(p, p.relative_to(folder).as_posix())
    with zipfile.ZipFile(zip_path, "r") as z:
        bad = z.testzip()
        cnt = len(z.namelist())
    return zip_path.stat().st_size / (1024 * 1024), cnt, bad


def main() -> int:
    if not AES_KEY:
        print("ERROR: Set P3R_AES_KEY environment variable before running.", file=sys.stderr)
        return 1
    ffprobe_path = shutil.which("ffprobe")
    pc0001_rel = Path("P3R/Content/Xrd777/CriData/Stream/Movie_VP9/Battle/MS_Btl_Cutin_PC0001_VP9.usm")
    pc0006_rel = Path("P3R/Content/Xrd777/CriData/Stream/Movie_VP9/Battle/MS_Btl_Cutin_PC0006_VP9.usm")

    # 1. Upscale PC0001 (2048x1024 -> 4096x2048 & 2048x1024 SS) and PC0006 (1024x512 -> 4096x2048 & 1024x512 SS)
    p1_4k, p1_ss = upscale_extra_usm(pc0001_rel, "2", 2048, 1024, ffprobe_path)
    p6_4k, p6_ss = upscale_extra_usm(pc0006_rel, "4", 1024, 512, ffprobe_path)

    # 2. Patch PC0001 + PC0006 ManaMovie assets for True 4K
    mana_extra_dir = Path("./upscaled_work/extra_mana_4k")
    if mana_extra_dir.exists():
        shutil.rmtree(mana_extra_dir)
    n_mana = patch_mana_assets_4k(mana_extra_dir)

    # 3. Update 1080p Supersampled release folder
    ss_dir = REL_ROOT / "02_Supersampled_1080p_2048x1024_VP9"
    ss_ue = ss_dir / "UnrealEssentials"
    if ss_ue.exists():
        shutil.rmtree(ss_ue)
    for rel, src in [(pc0001_rel, p1_ss), (pc0006_rel, p6_ss)]:
        dst = ss_ue / rel
        dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(src, dst)
    cfg_ss = json.loads(json.dumps(MODCONFIG_BASE))
    cfg_ss["ModName"] = "Colorful Cut-ins (Upscaled - 1080p Supersampled)"
    cfg_ss["ModDescription"] = "Makes the cut-ins more colorful and higher quality (recommended for 1080p)."
    (ss_dir / "ModConfig.json").write_text(json.dumps(cfg_ss, indent=2) + "\n", encoding="utf-8")
    (ss_dir / "Sewer56.Update.Metadata.json").unlink(missing_ok=True)
    write_banner_assets(ss_dir)

    # 4. Update True 4K release folder
    k4_dir = REL_ROOT / "03_True_4K_4096x2048_VP9"
    k4_ue = k4_dir / "UnrealEssentials"
    if k4_ue.exists():
        shutil.rmtree(k4_ue)
    for rel, src in [(pc0001_rel, p1_4k), (pc0006_rel, p6_4k)]:
        dst = k4_ue / rel
        dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(src, dst)
    for ua in sorted(mana_extra_dir.rglob("*.uasset")):
        dst = k4_ue / ua.relative_to(mana_extra_dir)
        dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(ua, dst)
    cfg_4k = json.loads(json.dumps(MODCONFIG_BASE))
    cfg_4k["ModName"] = "Colorful Cut-ins (Upscaled - True 4K)"
    cfg_4k["ModDescription"] = "Makes the cut-ins more colorful and higher quality (recommended for 1440p/4K)."
    (k4_dir / "ModConfig.json").write_text(json.dumps(cfg_4k, indent=2) + "\n", encoding="utf-8")
    (k4_dir / "Sewer56.Update.Metadata.json").unlink(missing_ok=True)
    write_banner_assets(k4_dir)

    # Also save GameBanana preview banner copy at release root
    Image.open(BANNER_JPG).convert("RGB").resize((1920, 1200), Image.LANCZOS).save(
        REL_ROOT / "GameBanana_Banner_Upscaled.png", "PNG"
    )

    # 5. Rebuild and verify both upscaled zips
    ss_mb, ss_cnt, ss_bad = rebuild_zip(
        ss_dir, REL_ROOT / "Colorful_Cutins_02_Upscaled_1080p_Supersampled_2048x1024_VP9.zip"
    )
    k4_mb, k4_cnt, k4_bad = rebuild_zip(
        k4_dir, REL_ROOT / "Colorful_Cutins_03_Upscaled_True_4K_4096x2048_VP9.zip"
    )

    # Verify PC0001 & PC0006 headers in both folders
    for label, p in [
        ("SS_PC0001", ss_ue / pc0001_rel),
        ("SS_PC0006", ss_ue / pc0006_rel),
        ("4K_PC0001", k4_ue / pc0001_rel),
        ("4K_PC0006", k4_ue / pc0006_rel),
    ]:
        hd = Usm.open(str(p)).videos[0]._header_page
        print(f"{label}: {hd['width'].val}x{hd['height'].val} {hd['total_frames'].val}f {hd['framerate_n'].val}/{hd['framerate_d'].val} codec={hd['mpeg_codec'].val} size={p.stat().st_size}")

    print(f"EXTRA_MANA_4K_VERIFIED: {n_mana}/4")
    print(f"ZIP_SS: {ss_mb:.1f}MB files={ss_cnt} testzip={ss_bad}")
    print(f"ZIP_4K: {k4_mb:.1f}MB files={k4_cnt} testzip={k4_bad}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
