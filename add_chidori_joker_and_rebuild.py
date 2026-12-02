import json
import os
import shutil
import subprocess
import sys
import tempfile
import zipfile
from pathlib import Path
from wannacri.usm import OpMode, Usm
from wannacri.usm.media.video import Vp9

P3R_PAKS = Path(
    os.environ.get("P3R_PAKS", r"C:\Program Files (x86)\Steam\steamapps\common\P3R\P3R\Content\Paks")
)
PAK0 = P3R_PAKS / "pakchunk0-WindowsNoEditor.pak"
AES_KEY = os.environ.get("P3R_AES_KEY", "")
REPAK_EXE = Path(os.environ.get("REPAK_EXE", "./tools/repak/repak.exe")).resolve()
RETOC_EXE = Path(os.environ.get("RETOC_EXE", "./tools/retoc/retoc.exe")).resolve()
UASSETGUI_EXE = Path(os.environ.get("UASSETGUI_EXE", "./tools/UAssetGUI.exe")).resolve()
REALESRGAN_EXE = Path("./tools/realesrgan/realesrgan-ncnn-vulkan.exe").resolve()
MODELS_DIR = Path("./tools/realesrgan/models").resolve()

VANILLA_EXTRA = Path("./upscaled_work/vanilla_extra")
EXTRA_OUT_4K = Path("./upscaled_work/extra_4k")
EXTRA_OUT_SS = Path("./upscaled_work/extra_ss")
REL_ROOT = Path("./release_gamebanana")

NEW_RELS = [
    Path("P3R/Content/Xrd777/CriData/Stream/Movie_VP9/Battle/MS_Btl_Cutin_PC0213_VP9.usm"),
    Path("P3R/Content/Xrd777/CriData/Stream/Astrea/Movie_VP9/Battle/MS_Btl_Cutin_PC0251_VP9.usm"),
]


def mux_vp9_usm(ivf_path: Path, dst_usm: Path, ffprobe_path: str | None) -> None:
    vid = Vp9(str(ivf_path), ffprobe_path=ffprobe_path)
    out_usm = Usm(videos=[vid], version=vid.crid_page["fmtver"].val)
    dst_usm.parent.mkdir(parents=True, exist_ok=True)
    with open(dst_usm, "wb") as f:
        for pkt in out_usm.stream(OpMode.NONE, encoding="shift-jis"):
            f.write(pkt)


def process_usm(rel: Path, ffprobe_path: str | None) -> tuple[Path, Path, str]:
    src = VANILLA_EXTRA / rel
    src.parent.mkdir(parents=True, exist_ok=True)
    if not src.exists():
        r = subprocess.run(
            [str(REPAK_EXE), "--aes-key", AES_KEY, "get", str(PAK0), rel.as_posix()],
            capture_output=True,
            check=True,
        )
        src.write_bytes(r.stdout)

    u = Usm.open(str(src), encoding="shift-jis")
    hd = u.videos[0]._header_page
    orig_w, orig_h = int(hd["width"].val), int(hd["height"].val)
    fps_n, fps_d = int(hd["framerate_n"].val), int(hd["framerate_d"].val)
    scale = "4" if orig_w <= 1024 else "2"

    out_4k = EXTRA_OUT_4K / rel
    out_ss = EXTRA_OUT_SS / rel

    with tempfile.TemporaryDirectory(prefix="boss_up_") as td:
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
            capture_output=True,
            check=True,
        )

        # True 4K (4096x2048)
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

        # 1080p Supersampled (native bounds)
        ivf_ss_dir = tdp / "ss"
        ivf_ss_dir.mkdir()
        ivf_ss = ivf_ss_dir / f"{src.stem}.ivf"
        subprocess.run(
            [
                "ffmpeg", "-v", "error", "-y",
                "-framerate", f"{fps_n}/{fps_d}",
                "-i", str(frames_out / "f_%04d.png"),
                "-vf", f"scale={orig_w}:{orig_h}:flags=lanczos+accurate_rnd+full_chroma_int,unsharp=3:3:0.35:3:3:0.0",
                "-c:v", "libvpx-vp9", "-pix_fmt", "yuv420p",
                "-crf", "14", "-b:v", "0", "-deadline", "good", "-cpu-used", "3",
                "-tile-columns", "1", "-row-mt", "1", "-threads", "0", "-g", "30",
                "-f", "ivf", str(ivf_ss),
            ],
            check=True,
        )
        mux_vp9_usm(ivf_ss, out_ss, ffprobe_path)

    info = f"{src.name}: orig={orig_w}x{orig_h} ({src.stat().st_size}B) -> ss={out_ss.stat().st_size}B, 4k={out_4k.stat().st_size}B"
    return out_4k, out_ss, info


def patch_mana_bosses(out_dir: Path) -> int:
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

    with tempfile.TemporaryDirectory(prefix="mana_boss_") as td:
        tdp = Path(td)
        leg_raw = tdp / "leg_raw"
        leg_edit = tdp / "leg_edit"
        zen_dir = tdp / "zen_dir"
        zen_unpacked = tdp / "zen_unpacked"
        ver_leg = tdp / "ver_leg"

        for flt in (
            "MS_Btl_Cutin_PC0213_VP9",
            "PlatformManaMovie_MS_Btl_Cutin_PC0213",
            "MS_Btl_Cutin_PC0251_VP9",
            "PlatformManaMovie_MS_Btl_Cutin_PC0251",
        ):
            subprocess.run(
                [str(RETOC_EXE), "--aes-key", AES_KEY, "to-legacy", str(P3R_PAKS), str(leg_raw), "--filter", flt],
                capture_output=True, text=True, check=True,
            )

        rels = sorted(p.relative_to(leg_raw) for p in leg_raw.rglob("*.uasset"))
        if len(rels) != 4:
            raise RuntimeError(f"Expected 4 ManaMovie uassets for PC0213+PC0251, got {len(rels)}")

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
        zen_utoc = zen_dir / "boss_4k_P.utoc"
        subprocess.run([str(RETOC_EXE), "to-zen", "--version", "UE4_27", str(leg_edit), str(zen_utoc)], capture_output=True, check=True)
        subprocess.run([str(RETOC_EXE), "unpack", str(zen_utoc), str(zen_unpacked)], capture_output=True, check=True)
        subprocess.run([str(RETOC_EXE), "to-legacy", str(zen_dir), str(ver_leg)], capture_output=True, check=True)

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


def rebuild_zip(folder: Path, zip_path: Path) -> tuple[float, int, int, str | None]:
    if zip_path.exists():
        zip_path.unlink()
    with zipfile.ZipFile(zip_path, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=6) as z:
        for p in sorted(folder.rglob("*")):
            if p.is_file():
                z.write(p, p.relative_to(folder).as_posix())
    with zipfile.ZipFile(zip_path, "r") as z:
        bad = z.testzip()
        names = z.namelist()
        usms = sum(1 for n in names if n.endswith(".usm"))
    return zip_path.stat().st_size / (1024 * 1024), len(names), usms, bad


def main() -> int:
    if not AES_KEY:
        print("ERROR: Set P3R_AES_KEY environment variable before running.", file=sys.stderr)
        return 1
    ffprobe_path = shutil.which("ffprobe")
    ss_dir = REL_ROOT / "02_Supersampled_1080p_2048x1024_VP9"
    k4_dir = REL_ROOT / "03_True_4K_4096x2048_VP9"

    for rel in NEW_RELS:
        out_4k, out_ss, info = process_usm(rel, ffprobe_path)
        print("PROCESSED:", info, flush=True)
        dst_ss = ss_dir / "UnrealEssentials" / rel
        dst_4k = k4_dir / "UnrealEssentials" / rel
        dst_ss.parent.mkdir(parents=True, exist_ok=True)
        dst_4k.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(out_ss, dst_ss)
        shutil.copy2(out_4k, dst_4k)

    mana_boss_dir = Path("./upscaled_work/boss_mana_4k")
    if mana_boss_dir.exists():
        shutil.rmtree(mana_boss_dir)
    n_mana = patch_mana_bosses(mana_boss_dir)
    for ua in sorted(mana_boss_dir.rglob("*.uasset")):
        dst = k4_dir / "UnrealEssentials" / ua.relative_to(mana_boss_dir)
        dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(ua, dst)

    ss_mb, ss_files, ss_usms, ss_bad = rebuild_zip(ss_dir, REL_ROOT / "Colorful Cut-ins (Upscaled).zip")
    k4_mb, k4_files, k4_usms, k4_bad = rebuild_zip(k4_dir, REL_ROOT / "Colorful Cut-ins (Upscaled - 4K).zip")

    # Verify 18/18 game cutins present in both
    r_list = subprocess.run([str(REPAK_EXE), "--aes-key", AES_KEY, "list", str(PAK0)], capture_output=True, text=True, check=True)
    game_names = {Path(l.strip()).name.lower() for l in r_list.stdout.splitlines() if "cutin" in l.lower() and l.lower().endswith(".usm")}
    ss_names = {p.name.lower() for p in ss_dir.rglob("*.usm")}
    k4_names = {p.name.lower() for p in k4_dir.rglob("*.usm")}

    print(f"BOSS_MANA_4K_VERIFIED: {n_mana}/4")
    print(f"GAME_COVERAGE_SS: {len(game_names & ss_names)}/{len(game_names)} missing={sorted(game_names - ss_names)}")
    print(f"GAME_COVERAGE_4K: {len(game_names & k4_names)}/{len(game_names)} missing={sorted(game_names - k4_names)}")
    print(f"ZIP_1080P: {ss_mb:.1f}MB files={ss_files} usms={ss_usms} testzip={ss_bad}")
    print(f"ZIP_4K:    {k4_mb:.1f}MB files={k4_files} usms={k4_usms} testzip={k4_bad}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
