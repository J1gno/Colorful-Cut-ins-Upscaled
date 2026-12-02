import os
import subprocess
import sys
import tempfile
from pathlib import Path
from PIL import Image

SRC_DIR = Path("./morbius")
DST_DIR = Path("./upscaled_work/images")
REALESRGAN_EXE = Path("./tools/realesrgan/realesrgan-ncnn-vulkan.exe").resolve()
MODELS_DIR = Path("./tools/realesrgan/models").resolve()
MODEL_NAME = "realesrgan-x4plus-anime"
EXTS = {".png", ".dds", ".jpg", ".webp"}


def upscale_file(src: Path, dst: Path) -> None:
    dst.parent.mkdir(parents=True, exist_ok=True)
    ext = src.suffix.lower()

    with tempfile.TemporaryDirectory() as td:
        td_path = Path(td)
        img = Image.open(src)
        has_alpha = "A" in img.getbands()
        in_png = td_path / "in.png"
        out_png = td_path / "out.png"
        img.convert("RGBA" if has_alpha else "RGB").save(in_png, "PNG")

        cmd = [
            str(REALESRGAN_EXE),
            "-i", str(in_png),
            "-o", str(out_png),
            "-n", MODEL_NAME,
            "-m", str(MODELS_DIR),
            "-f", "png",
        ]
        res = subprocess.run(cmd, capture_output=True, text=True)
        if res.returncode != 0 or not out_png.exists():
            raise RuntimeError((res.stderr or res.stdout or f"exit {res.returncode}").strip())

        out_img = Image.open(out_png)
        if ext == ".png":
            out_img.convert("RGBA" if has_alpha else "RGB").save(dst, "PNG")
        elif ext == ".webp":
            out_img.convert("RGBA" if has_alpha else "RGB").save(dst, "WEBP", lossless=True)
        elif ext == ".jpg":
            out_img.convert("RGB").save(dst, "JPEG", quality=95)
        elif ext == ".dds":
            out_img.convert("RGBA" if has_alpha else "RGB").save(dst, "DDS")


def main() -> int:
    DST_DIR.mkdir(parents=True, exist_ok=True)
    files = sorted(
        p for p in SRC_DIR.rglob("*")
        if p.is_file() and p.suffix.lower() in EXTS
    )
    upscaled = 0
    errors = 0

    for src in files:
        rel = src.relative_to(SRC_DIR)
        dst = DST_DIR / rel
        try:
            upscale_file(src, dst)
            upscaled += 1
        except Exception as e:
            errors += 1
            print(f"ERROR: {rel}: {e}", file=sys.stderr)

    print(f"Static images upscaled: {upscaled} (errors: {errors})")
    return 1 if errors else 0


if __name__ == "__main__":
    raise SystemExit(main())
