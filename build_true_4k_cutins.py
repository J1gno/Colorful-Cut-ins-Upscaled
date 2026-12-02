import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path
from wannacri.usm import Usm

P3R_PAKS = Path(
    os.environ.get("P3R_PAKS", r"C:\Program Files (x86)\Steam\steamapps\common\P3R\P3R\Content\Paks")
)
AES_KEY = os.environ.get("P3R_AES_KEY", "")
RETOC_EXE = Path(os.environ.get("RETOC_EXE", "./tools/retoc/retoc.exe")).resolve()
UASSETGUI_EXE = Path(os.environ.get("UASSETGUI_EXE", "./tools/UAssetGUI.exe")).resolve()

ORIG_BACKUP = Path("./morbius_original_backup")
USM_4K_SRC = Path("./upscaled_work/usm_upscaled")
OUT_ROOT = Path("./upscaled_work/true_4k_cutins")
OUT_MORBIUS = OUT_ROOT / "morbius"
OUT_MANA_FLAT = OUT_ROOT / "mana_uassets_4k"


def extract_pc_key(usm_rel: Path) -> tuple[str, str]:
    """Return (area, canonical_id_lower) e.g. ('Astrea', 'pc0011_enemy') or ('Xrd777', 'pc0002')."""
    s = str(usm_rel).replace("\\", "/")
    area = "Astrea" if "/Astrea/" in s else "Xrd777"
    stem = usm_rel.stem
    m = re.search(r"MS_Btl_Cutin_(.+?)(?:_VP9)?$", stem, flags=re.IGNORECASE)
    if not m:
        raise ValueError(f"Cannot parse cutin ID from {usm_rel}")
    return area, m.group(1).lower()


def extract_uasset_key(rel: Path) -> tuple[str, str, str]:
    """Return (kind, area, canonical_id_lower) for MovieSource_VP9 or PlatformManaMovie."""
    s = str(rel).replace("\\", "/")
    area = "Astrea" if "/Astrea/" in s else "Xrd777"
    stem = rel.stem
    m1 = re.match(r"^MS_Btl_Cutin_(.+?)_VP9$", stem, flags=re.IGNORECASE)
    if m1:
        return "MovieSource_VP9", area, m1.group(1).lower()
    m2 = re.match(r"^PlatformManaMovie_MS_Btl_Cutin_(.+)$", stem, flags=re.IGNORECASE)
    if m2:
        return "PlatformManaMovie", area, m2.group(1).lower()
    return "Other", area, stem.lower()


def patch_dimensions(obj) -> int:
    changed = 0
    if isinstance(obj, dict):
        if obj.get("Name") in ("TextureDimensions", "DisplayDimensions") and obj.get("Value") == [2048, 1024]:
            obj["Value"] = [4096, 2048]
            changed += 1
        for v in obj.values():
            changed += patch_dimensions(v)
    elif isinstance(obj, list):
        for x in obj:
            changed += patch_dimensions(x)
    return changed


def collect_dimensions(obj, found: list) -> None:
    if isinstance(obj, dict):
        if (
            obj.get("$type", "").startswith("UAssetAPI.PropertyTypes.Structs.IntPointPropertyData")
            and obj.get("Name") in ("TextureDimensions", "DisplayDimensions")
            and isinstance(obj.get("Value"), list)
        ):
            found.append((obj["Name"], obj["Value"]))
        for v in obj.values():
            collect_dimensions(v, found)
    elif isinstance(obj, list):
        for x in obj:
            collect_dimensions(x, found)


def main() -> int:
    if not P3R_PAKS.exists():
        print(f"ERROR: P3R Paks not found at {P3R_PAKS}", file=sys.stderr)
        return 1
    if not AES_KEY:
        print("ERROR: Set P3R_AES_KEY environment variable before running.", file=sys.stderr)
        return 1

    # 1. Discover which (area, pc_id) keys are needed per character subfolder
    char_needed: dict[str, set[tuple[str, str]]] = {}
    all_needed_keys: set[tuple[str, str]] = set()
    usm_files = sorted(p.relative_to(USM_4K_SRC) for p in USM_4K_SRC.rglob("*.usm") if p.is_file())
    for rel in usm_files:
        char_folder = rel.parts[0]
        key = extract_pc_key(rel)
        char_needed.setdefault(char_folder, set()).add(key)
        all_needed_keys.add(key)

    with tempfile.TemporaryDirectory(prefix="p3r_4k_") as td:
        tdp = Path(td)
        leg_raw = tdp / "leg_raw"
        leg_edit = tdp / "leg_edit"
        zen_dir = tdp / "zen_dir"
        zen_unpacked = tdp / "zen_unpacked"
        ver_leg = tdp / "ver_leg"

        # 2. Extract base ManaMovie assets from P3R Paks (read-only)
        for flt in ("MS_Btl_Cutin", "PlatformManaMovie_MS_Btl_Cutin"):
            r = subprocess.run(
                [str(RETOC_EXE), "--aes-key", AES_KEY, "to-legacy", str(P3R_PAKS), str(leg_raw), "--filter", flt],
                capture_output=True,
                text=True,
            )
            if r.returncode != 0:
                print(f"ERROR: retoc to-legacy failed: {r.stderr.strip()}", file=sys.stderr)
                return 1

        # Index extracted legacy assets by (area, id) -> [rel_paths]
        matched_assets: dict[tuple[str, str], list[Path]] = {}
        unique_rels_to_patch: list[Path] = []
        seen_rels: set[Path] = set()

        for u in sorted(leg_raw.rglob("*.uasset")):
            rel = u.relative_to(leg_raw)
            kind, area, cid = extract_uasset_key(rel)
            if kind in ("MovieSource_VP9", "PlatformManaMovie") and (area, cid) in all_needed_keys:
                matched_assets.setdefault((area, cid), []).append(rel)
                if rel not in seen_rels:
                    seen_rels.add(rel)
                    unique_rels_to_patch.append(rel)

        missing_keys = [k for k in sorted(all_needed_keys) if len(matched_assets.get(k, [])) < 2]
        if missing_keys:
            print(f"ERROR: Missing ManaMovie pair for keys: {missing_keys}", file=sys.stderr)
            return 1

        # 3. Patch each needed legacy .uasset via UAssetGUI tojson -> edit -> fromjson
        patched_count = 0
        for rel in unique_rels_to_patch:
            src_u = leg_raw / rel
            jpath = tdp / f"{rel.stem}_{patched_count}.json"
            r1 = subprocess.run(
                [str(UASSETGUI_EXE), "tojson", str(src_u), str(jpath), "VER_UE4_27"],
                capture_output=True,
                text=True,
            )
            if r1.returncode != 0 or not jpath.exists():
                print(f"ERROR: UAssetGUI tojson failed on {rel}", file=sys.stderr)
                return 1

            data = json.loads(jpath.read_text(encoding="utf-8"))
            ch = patch_dimensions(data)
            if ch != 2:
                print(f"ERROR: Expected 2 dimension edits in {rel}, got {ch}", file=sys.stderr)
                return 1

            jpath.write_text(json.dumps(data), encoding="utf-8")
            dst_u = leg_edit / rel
            dst_u.parent.mkdir(parents=True, exist_ok=True)
            r2 = subprocess.run(
                [str(UASSETGUI_EXE), "fromjson", str(jpath), str(dst_u)],
                capture_output=True,
                text=True,
            )
            if r2.returncode != 0 or not dst_u.exists():
                print(f"ERROR: UAssetGUI fromjson failed on {rel}", file=sys.stderr)
                return 1
            patched_count += 1

        # 4. Convert all patched legacy assets to UE4_27 Zen .utoc & unpack loose Zen .uassets
        zen_dir.mkdir()
        shutil.copy2(P3R_PAKS / "global.utoc", zen_dir / "global.utoc")
        shutil.copy2(P3R_PAKS / "global.ucas", zen_dir / "global.ucas")
        zen_utoc = zen_dir / "cutin_4k_P.utoc"

        r3 = subprocess.run(
            [str(RETOC_EXE), "to-zen", "--version", "UE4_27", str(leg_edit), str(zen_utoc)],
            capture_output=True,
            text=True,
        )
        if r3.returncode != 0:
            print(f"ERROR: retoc to-zen failed: {r3.stderr.strip()}", file=sys.stderr)
            return 1

        r4 = subprocess.run(
            [str(RETOC_EXE), "unpack", str(zen_utoc), str(zen_unpacked)],
            capture_output=True,
            text=True,
        )
        if r4.returncode != 0:
            print(f"ERROR: retoc unpack failed: {r4.stderr.strip()}", file=sys.stderr)
            return 1

        # 5. Round-trip verify EVERY Zen .uasset via retoc to-legacy + UAssetGUI tojson
        r5 = subprocess.run(
            [str(RETOC_EXE), "to-legacy", str(zen_dir), str(ver_leg)],
            capture_output=True,
            text=True,
        )
        if r5.returncode != 0:
            print(f"ERROR: verification to-legacy failed: {r5.stderr.strip()}", file=sys.stderr)
            return 1

        verified_uassets = 0
        for rel in unique_rels_to_patch:
            vu = ver_leg / rel
            if not vu.exists():
                print(f"ERROR: verified legacy asset missing: {rel}", file=sys.stderr)
                return 1
            vj = tdp / f"ver_{verified_uassets}.json"
            subprocess.run([str(UASSETGUI_EXE), "tojson", str(vu), str(vj), "VER_UE4_27"], check=True)
            vdata = json.loads(vj.read_text(encoding="utf-8"))
            dims: list = []
            collect_dimensions(vdata, dims)
            if len(dims) != 2 or any(val != [4096, 2048] for _, val in dims):
                print(f"ERROR: dimension verification failed for {rel}: {dims}", file=sys.stderr)
                return 1
            verified_uassets += 1

        # 6. Assemble clean separate folder ./upscaled_work/true_4k_cutins
        if OUT_ROOT.exists():
            shutil.rmtree(OUT_ROOT)
        OUT_MORBIUS.mkdir(parents=True, exist_ok=True)
        OUT_MANA_FLAT.mkdir(parents=True, exist_ok=True)

        # Save flat copy of all unique patched Zen ManaMovie .uassets
        for rel in unique_rels_to_patch:
            src_z = zen_unpacked / rel
            dst_f = OUT_MANA_FLAT / rel
            dst_f.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(src_z, dst_f)

        # Assemble per-character morbius folder: 4K .usm + original T_Btl_Catin_*.uasset + patched ManaMovie .uassets
        copied_usm = 0
        copied_t_uasset = 0
        copied_mana_uasset = 0

        for rel in usm_files:
            dst = OUT_MORBIUS / rel
            dst.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(USM_4K_SRC / rel, dst)
            copied_usm += 1

        for orig_ua in sorted(ORIG_BACKUP.rglob("*.uasset")):
            rel = orig_ua.relative_to(ORIG_BACKUP)
            dst = OUT_MORBIUS / rel
            dst.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(orig_ua, dst)
            copied_t_uasset += 1

        for char_folder, keys in sorted(char_needed.items()):
            for key in sorted(keys):
                for mrel in matched_assets[key]:
                    dst = OUT_MORBIUS / char_folder / mrel
                    dst.parent.mkdir(parents=True, exist_ok=True)
                    shutil.copy2(zen_unpacked / mrel, dst)
                    copied_mana_uasset += 1

    # Verify all 41 .usm in OUT_MORBIUS are 4096x2048 VP9
    usm_4k_verified = 0
    for p in sorted(OUT_MORBIUS.rglob("*.usm")):
        hd = Usm.open(str(p)).videos[0]._header_page
        if (hd["width"].val, hd["height"].val, hd["mpeg_codec"].val) == (4096, 2048, 9):
            usm_4k_verified += 1

    print(
        f"SUCCESS: unique_mana_uassets_patched_and_verified={verified_uassets}/{len(unique_rels_to_patch)} | "
        f"usm_4k_copied={copied_usm} (verified_4096x2048={usm_4k_verified}) | "
        f"t_catin_uassets_copied={copied_t_uasset} | "
        f"per_char_mana_uassets_placed={copied_mana_uasset} | "
        f"out_dir={OUT_ROOT.resolve()}"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
