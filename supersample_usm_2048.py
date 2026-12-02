import concurrent.futures
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path
from wannacri.usm import OpMode, Usm
from wannacri.usm.media.video import Vp9

ORIG_DIR = Path("./morbius_original_backup")
SRC_4K_DIR = Path("./upscaled_work/usm_upscaled")
OUT_2K_DIR = Path("./upscaled_work/usm_supersampled_2048")
MORBIUS_DIR = Path("./morbius")


def process_one(rel: Path, ffprobe_path: str | None) -> tuple[str, int, int, int, int, int]:
    src_4k = SRC_4K_DIR / rel
    orig_src = ORIG_DIR / rel
    out_2k = OUT_2K_DIR / rel
    morbius_dst = MORBIUS_DIR / rel

    ou = Usm.open(str(orig_src))
    ohd = ou.videos[0]._header_page
    fps_n = int(ohd["framerate_n"].val)
    fps_d = int(ohd["framerate_d"].val)
    if fps_n <= 0 or fps_d <= 0:
        fps_n, fps_d = 30000, 1001

    u4k = Usm.open(str(src_4k))
    with tempfile.TemporaryDirectory(prefix="usm_ss_") as td:
        td_path = Path(td)
        demux_dir = td_path / "demux"
        demux_dir.mkdir()
        u4k.demux(str(demux_dir), save_video=True, save_audio=False, save_alpha=False)
        demuxed = [p for p in demux_dir.rglob("*") if p.is_file()]
        if not demuxed:
            raise RuntimeError("demux produced no video stream")

        in_ivf = td_path / "in_4k.ivf"
        demuxed[0].replace(in_ivf)

        out_ivf = td_path / f"{src_4k.stem}.ivf"
        enc = subprocess.run(
            [
                "ffmpeg", "-v", "error", "-y",
                "-i", str(in_ivf),
                "-vf", "scale=2048:1024:flags=lanczos+accurate_rnd+full_chroma_int,unsharp=3:3:0.35:3:3:0.0",
                "-r", f"{fps_n}/{fps_d}",
                "-c:v", "libvpx-vp9",
                "-pix_fmt", "yuv420p",
                "-crf", "14",
                "-b:v", "0",
                "-deadline", "good",
                "-cpu-used", "3",
                "-tile-columns", "1",
                "-row-mt", "1",
                "-threads", "4",
                "-g", "30",
                "-f", "ivf",
                str(out_ivf),
            ],
            capture_output=True,
            text=True,
        )
        if enc.returncode != 0 or not out_ivf.exists():
            raise RuntimeError(f"ffmpeg failed: {enc.stderr.strip()}")

        vid = Vp9(str(out_ivf), ffprobe_path=ffprobe_path)
        out_usm = Usm(videos=[vid], version=vid.crid_page["fmtver"].val)
        tmp_usm = td_path / f"{src_4k.stem}.usm"
        with open(tmp_usm, "wb") as f:
            for pkt in out_usm.stream(OpMode.NONE, encoding="shift-jis"):
                f.write(pkt)

        out_2k.parent.mkdir(parents=True, exist_ok=True)
        morbius_dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(tmp_usm, out_2k)
        shutil.copy2(tmp_usm, morbius_dst)

    vu = Usm.open(str(morbius_dst))
    vhd = vu.videos[0]._header_page
    return (
        str(rel),
        int(vhd["width"].val),
        int(vhd["height"].val),
        int(vhd["total_frames"].val),
        int(vhd["framerate_n"].val),
        int(vhd["framerate_d"].val),
    )


def main() -> int:
    ffprobe_path = shutil.which("ffprobe")
    rels = sorted(p.relative_to(SRC_4K_DIR) for p in SRC_4K_DIR.rglob("*.usm") if p.is_file())
    ok = 0
    errors = []
    t0 = time.time()

    with concurrent.futures.ThreadPoolExecutor(max_workers=4) as ex:
        futs = {ex.submit(process_one, r, ffprobe_path): r for r in rels}
        for fut in concurrent.futures.as_completed(futs):
            rel = futs[fut]
            try:
                _, w, h, nf, fn, fd = fut.result()
                if (w, h, nf) != (2048, 1024, 60):
                    raise RuntimeError(f"unexpected output {w}x{h} {nf}f")
                ok += 1
            except Exception as e:
                errors.append((str(rel), str(e)))
                print(f"ERROR: {rel}: {e}", file=sys.stderr, flush=True)

    print(
        f"SUMMARY: supersampled_ok={ok}/{len(rels)}, errors={len(errors)}, "
        f"elapsed={time.time()-t0:.1f}s"
    )
    return 1 if errors else 0


if __name__ == "__main__":
    raise SystemExit(main())
