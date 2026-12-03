"""
Fase 2 (Langkah 5): Pemotongan non-overlapping 3x (1536x1536 -> 512x512),
pembuatan preview peta grid spasial, dan generasi log_dataset_v2.csv.

Penggunaan (dari folder Preprocessing):
  python tile_dataset_v2.py ../dataset_v2_raw --dst ../dataset_v2_tiles --log ../log_dataset_v2.csv
"""
import argparse
import csv
import re
from pathlib import Path

import cv2
import numpy as np

RAW_RE = re.compile(r"^([a-z]+)_([a-z0-9]+)_(\d{8})\.(jpe?g|png)$", re.IGNORECASE)

SPLIT_COLOR = {
    "train": (0, 200, 0),
    "val": (0, 210, 255),
    "test": (0, 0, 240),
}


def col_to_split(col: int) -> str:
    if col in (0, 1, 2):
        return "train"
    if col == 3:
        return "val"
    return "test"


def build_grid_preview(img, location, dt, x0, y0, raw_crop, n_rows, n_cols):
    h, w = img.shape[:2]
    scale = 1600.0 / float(w)
    vis = cv2.resize(img, (1600, int(round(h * scale))), interpolation=cv2.INTER_AREA)

    for r in range(n_rows):
        for c in range(n_cols):
            x_raw = x0 + c * raw_crop
            y_raw = y0 + r * raw_crop
            x1 = int(round(x_raw * scale))
            y1 = int(round(y_raw * scale))
            x2 = int(round((x_raw + raw_crop) * scale))
            y2 = int(round((y_raw + raw_crop) * scale))

            split = col_to_split(c)
            color = SPLIT_COLOR[split]
            cv2.rectangle(vis, (x1, y1), (x2, y2), color, 3)

            label = f"r{r}c{c} ({split})"
            cv2.rectangle(vis, (x1 + 4, y1 + 4), (x1 + 185, y1 + 36), (20, 20, 20), -1)
            cv2.putText(vis, label, (x1 + 10, y1 + 27),
                        cv2.FONT_HERSHEY_SIMPLEX, 0.65, color, 2, cv2.LINE_AA)

    cv2.rectangle(vis, (0, 0), (vis.shape[1], 40), (15, 15, 15), -1)
    cv2.putText(
        vis,
        f"Grid Preview 3x Non-Overlapping | {location} | {dt} | crop={raw_crop}px -> 512px",
        (14, 27), cv2.FONT_HERSHEY_SIMPLEX, 0.75, (255, 255, 255), 2, cv2.LINE_AA,
    )
    return vis


def main():
    p = argparse.ArgumentParser()
    p.add_argument("src", help="Folder sumber citra penuh (mis. ../dataset_v2_raw)")
    p.add_argument("--dst", required=True, help="Folder keluaran tile (mis. ../dataset_v2_tiles)")
    p.add_argument("--log", required=True, help="Path keluaran CSV log (mis. ../log_dataset_v2.csv)")
    p.add_argument("--raw-crop", type=int, default=1536)
    p.add_argument("--tile-size", type=int, default=512)
    p.add_argument("--eye-alt-m", type=int, default=815)
    a = p.parse_args()

    src = Path(a.src)
    dst = Path(a.dst)
    dst.mkdir(parents=True, exist_ok=True)
    raw_crop = a.raw_crop
    tile_size = a.tile_size
    downscale = round(raw_crop / tile_size, 2)

    raw_files = sorted([f for f in src.iterdir() if f.is_file() and RAW_RE.match(f.name)])
    if not raw_files:
        raise SystemExit(f"Tidak ada citra raw yang cocok pola di {src}")

    rows = []
    for f in raw_files:
        m = RAW_RE.match(f.name)
        loc, block, dt = m.group(1).lower(), m.group(2).lower(), m.group(3)
        img = cv2.imread(str(f), cv2.IMREAD_COLOR)
        if img is None:
            raise SystemExit(f"Gagal membaca {f}")
        h, w = img.shape[:2]

        n_cols = w // raw_crop
        n_rows = h // raw_crop
        x0 = (w - n_cols * raw_crop) // 2
        y0 = (h - n_rows * raw_crop) // 2

        out_sub = dst / loc / dt
        out_sub.mkdir(parents=True, exist_ok=True)

        for r in range(n_rows):
            for c in range(n_cols):
                x_raw = x0 + c * raw_crop
                y_raw = y0 + r * raw_crop
                crop = img[y_raw:y_raw + raw_crop, x_raw:x_raw + raw_crop]
                tile = cv2.resize(crop, (tile_size, tile_size), interpolation=cv2.INTER_AREA)

                tile_name = f"{loc}_{block}_{dt}_r{r}c{c}.png"
                tile_path = out_sub / tile_name
                cv2.imwrite(str(tile_path), tile)

                gray = cv2.cvtColor(tile, cv2.COLOR_BGR2GRAY)
                rel_path = f"dataset_v2_tiles/{loc}/{dt}/{tile_name}"
                rows.append({
                    "tile_name": tile_name,
                    "rel_path": rel_path,
                    "location": loc,
                    "block": block,
                    "date": dt,
                    "row": r,
                    "col": c,
                    "x_raw": x_raw,
                    "y_raw": y_raw,
                    "raw_crop_px": raw_crop,
                    "tile_size_px": tile_size,
                    "downscale_factor": downscale,
                    "eye_alt_m": a.eye_alt_m,
                    "split_spatial": col_to_split(c),
                    "gray_mean": round(float(gray.mean()), 2),
                    "gray_std": round(float(gray.std()), 2),
                    "selected_for_labelme": "no",
                    "manual_count": "",
                    "notes": "",
                })

        if dt == "08052023":
            prev = build_grid_preview(img, loc, dt, x0, y0, raw_crop, n_rows, n_cols)
            prev_path = dst / f"grid_preview_{loc}_{dt}.png"
            cv2.imwrite(str(prev_path), prev)
            print(f"Tersimpan preview: {prev_path}")

    log_path = Path(a.log)
    with open(log_path, "w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=list(rows[0].keys()))
        w.writeheader()
        w.writerows(rows)
    print(f"Selesai: {len(rows)} tile dari {len(raw_files)} citra -> {log_path}")


if __name__ == "__main__":
    main()
