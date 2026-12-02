import argparse
import queue
import shutil
import subprocess
import sys
import tempfile
import threading
import time
from pathlib import Path
from wannacri.usm import OpMode, Usm
from wannacri.usm.media.video import Vp9

SRC_DIR = Path("./morbius")
USM_DST_DIR = Path("./upscaled_work/usm")
UASSET_DST_DIR = Path("./upscaled_work/uasset_todo")
REALESRGAN_EXE = Path("./tools/realesrgan/realesrgan-ncnn-vulkan.exe").resolve()
MODELS_DIR = Path("./tools/realesrgan/models").resolve()
MODEL_NAME = "realesr-animevideov3"
SCALE = "2"


def stage_gpu(src: Path) -> tuple[Path, Path, int, int]:
    u = Usm.open(str(src))
    if not u.videos:
        raise RuntimeError("USM contains no video stream")
    if u.alphas:
        raise RuntimeError("USM contains separate alpha stream not yet handled")

    hd = u.videos[0]._header_page
    fps_n = int(hd["framerate_n"].val)
    fps_d = int(hd["framerate_d"].val)
    if fps_n <= 0 or fps_d <= 0:
        fps_n, fps_d = 30000, 1001

    td_path = Path(tempfile.mkdtemp(prefix="usm_up_"))
    try:
        demux_dir = td_path / "demux"
        frames_in = td_path / "frames_in"
        frames_out = td_path / "frames_out"
        demux_dir.mkdir()
        frames_in.mkdir()
        frames_out.mkdir()

        u.demux(str(demux_dir), save_video=True, save_audio=False, save_alpha=False)
        demuxed = [p for p in demux_dir.rglob("*") if p.is_file()]
        if not demuxed:
            raise RuntimeError("WannaCRI demux produced no video stream")

        raw_bin = td_path / "stream.bin"
        demuxed[0].replace(raw_bin)

        ext_res = subprocess.run(
            [
                "ffmpeg", "-v", "error", "-y",
                "-i", str(raw_bin),
                "-fps_mode", "passthrough",
                str(frames_in / "f_%04d.png"),
            ],
            capture_output=True,
            text=True,
        )
        if ext_res.returncode != 0:
            raise RuntimeError(f"ffmpeg extract failed: {ext_res.stderr.strip()}")

        in_count = len(list(frames_in.glob("f_*.png")))
        if in_count == 0:
            raise RuntimeError("ffmpeg extracted 0 frames")

        up_res = subprocess.run(
            [
                str(REALESRGAN_EXE),
                "-i", str(frames_in),
                "-o", str(frames_out),
                "-n", MODEL_NAME,
                "-s", SCALE,
                "-m", str(MODELS_DIR),
                "-j", "2:2:2",
                "-f", "png",
            ],
            capture_output=True,
            text=True,
        )
        if up_res.returncode != 0:
            raise RuntimeError(f"realesrgan failed: {(up_res.stderr or up_res.stdout).strip()}")

        out_count = len(list(frames_out.glob("f_*.png")))
        if out_count != in_count:
            raise RuntimeError(f"frame count mismatch: in={in_count}, out={out_count}")

        shutil.rmtree(frames_in, ignore_errors=True)
        shutil.rmtree(demux_dir, ignore_errors=True)
        raw_bin.unlink(missing_ok=True)
        return td_path, frames_out, fps_n, fps_d
    except Exception:
        shutil.rmtree(td_path, ignore_errors=True)
        raise


def stage_encode_mux(
    src: Path,
    dst: Path,
    td_path: Path,
    frames_out: Path,
    fps_n: int,
    fps_d: int,
    ffprobe_path: str | None,
) -> tuple[int, int, int, int, int]:
    try:
        dst.parent.mkdir(parents=True, exist_ok=True)
        ivf_path = td_path / f"{src.stem}.ivf"
        enc_res = subprocess.run(
            [
                "ffmpeg", "-v", "error", "-y",
                "-framerate", f"{fps_n}/{fps_d}",
                "-i", str(frames_out / "f_%04d.png"),
                "-c:v", "libvpx-vp9",
                "-pix_fmt", "yuv420p",
                "-crf", "18",
                "-b:v", "0",
                "-deadline", "good",
                "-cpu-used", "4",
                "-tile-columns", "2",
                "-row-mt", "1",
                "-threads", "0",
                "-g", "30",
                "-f", "ivf",
                str(ivf_path),
            ],
            capture_output=True,
            text=True,
        )
        if enc_res.returncode != 0 or not ivf_path.exists():
            raise RuntimeError(f"ffmpeg vp9 encode failed: {enc_res.stderr.strip()}")

        vid = Vp9(str(ivf_path), ffprobe_path=ffprobe_path)
        out_usm = Usm(videos=[vid], version=vid.crid_page["fmtver"].val)
        tmp_usm = td_path / f"{src.stem}.usm"
        with open(tmp_usm, "wb") as f:
            for pkt in out_usm.stream(OpMode.NONE, encoding="shift-jis"):
                f.write(pkt)

        shutil.copy2(tmp_usm, dst)

        vu = Usm.open(str(dst))
        vhd = vu.videos[0]._header_page
        return (
            int(vhd["width"].val),
            int(vhd["height"].val),
            int(vhd["total_frames"].val),
            int(vhd["framerate_n"].val),
            int(vhd["framerate_d"].val),
        )
    finally:
        shutil.rmtree(td_path, ignore_errors=True)


def copy_uassets() -> tuple[int, int]:
    UASSET_DST_DIR.mkdir(parents=True, exist_ok=True)
    files = sorted(p for p in SRC_DIR.rglob("*.uasset") if p.is_file())
    copied = 0
    errors = 0
    for src in files:
        rel = src.relative_to(SRC_DIR)
        dst = UASSET_DST_DIR / rel
        try:
            dst.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(src, dst)
            copied += 1
        except Exception as e:
            errors += 1
            print(f"ERROR uasset {rel}: {e}", file=sys.stderr, flush=True)
    return copied, errors


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--limit", type=int, default=0, help="Process at most N .usm files (0 = all)")
    ap.add_argument("--skip-existing", action="store_true", help="Skip already generated .usm outputs")
    ap.add_argument("--no-uasset", action="store_true", help="Skip copying .uasset files")
    ap.add_argument("--encode-workers", type=int, default=2, help="Parallel VP9 encode/mux workers")
    ap.add_argument("--verbose", action="store_true", help="Print progress per file")
    args = ap.parse_args()

    ffprobe_path = shutil.which("ffprobe")
    if not ffprobe_path or not shutil.which("ffmpeg"):
        print("ERROR: ffmpeg/ffprobe not found on PATH", file=sys.stderr)
        return 1
    if not REALESRGAN_EXE.exists():
        print(f"ERROR: {REALESRGAN_EXE} not found", file=sys.stderr)
        return 1

    usm_files = sorted(p for p in SRC_DIR.rglob("*.usm") if p.is_file())
    if args.limit > 0:
        usm_files = usm_files[: args.limit]

    t_start = time.time()
    uasset_ok = 0
    uasset_err = 0
    if not args.no_uasset:
        uasset_ok, uasset_err = copy_uassets()

    lock = threading.Lock()
    stats = {"ok": 0, "skipped": 0, "err": 0, "done": 0}
    total = len(usm_files)
    q: queue.Queue = queue.Queue(maxsize=2)

    def encoder_worker() -> None:
        while True:
            item = q.get()
            if item is None:
                q.task_done()
                return
            src, rel, dst, td_path, frames_out, fps_n, fps_d, t0 = item
            try:
                w, h, nf, fn, fd = stage_encode_mux(
                    src, dst, td_path, frames_out, fps_n, fps_d, ffprobe_path
                )
                with lock:
                    stats["ok"] += 1
                    stats["done"] += 1
                    done = stats["done"]
                if args.verbose:
                    print(
                        f"[{done}/{total}] OK {rel} -> {w}x{h} {nf}f {fn}/{fd} ({time.time()-t0:.1f}s)",
                        flush=True,
                    )
            except Exception as e:
                with lock:
                    stats["err"] += 1
                    stats["done"] += 1
                print(f"ERROR usm {rel}: {e}", file=sys.stderr, flush=True)
            finally:
                q.task_done()

    workers = [
        threading.Thread(target=encoder_worker, daemon=True)
        for _ in range(max(1, args.encode_workers))
    ]
    for w in workers:
        w.start()

    for src in usm_files:
        rel = src.relative_to(SRC_DIR)
        dst = USM_DST_DIR / rel
        if args.skip_existing and dst.exists() and dst.stat().st_size > 0:
            with lock:
                stats["skipped"] += 1
                stats["done"] += 1
            continue
        t0 = time.time()
        try:
            td_path, frames_out, fps_n, fps_d = stage_gpu(src)
            q.put((src, rel, dst, td_path, frames_out, fps_n, fps_d, t0))
        except Exception as e:
            with lock:
                stats["err"] += 1
                stats["done"] += 1
            print(f"ERROR usm {rel}: {e}", file=sys.stderr, flush=True)

    for _ in workers:
        q.put(None)
    for w in workers:
        w.join()

    elapsed = time.time() - t_start
    print(
        f"SUMMARY: usm_upscaled={stats['ok']}, usm_skipped={stats['skipped']}, "
        f"usm_errors={stats['err']}, uasset_copied={uasset_ok}, "
        f"uasset_errors={uasset_err}, elapsed={elapsed:.1f}s"
    )
    return 1 if (stats["err"] or uasset_err) else 0


if __name__ == "__main__":
    raise SystemExit(main())
