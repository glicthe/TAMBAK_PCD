"""
Fase 2 (Langkah 6.1): Konversi anotasi LabelMe JSON (15 tile) ke instance mask,
semantic mask, eroded interior seed mask, boundary mask, QC overlay, dan
memperbarui kolom manual_count di log_dataset_v2.csv.
"""
import argparse
import csv
import json
from pathlib import Path

import cv2
import numpy as np


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--src", default="../dataset_v2_to_annotate")
    p.add_argument("--dst", default="../dataset_v2_masks")
    p.add_argument("--log", default="../log_dataset_v2.csv")
    a = p.parse_args()

    src = Path(a.src)
    dst = Path(a.dst)
    for sub in ("instance", "semantic", "eroded", "boundary", "qc_overlay"):
        (dst / sub).mkdir(parents=True, exist_ok=True)

    log_rows = {}
    log_fields = None
    with open(a.log, newline="", encoding="utf-8") as fh:
        reader = csv.DictReader(fh)
        log_fields = list(reader.fieldnames)
        all_log = list(reader)
        for r in all_log:
            log_rows[r["tile_name"]] = r

    rng = np.random.default_rng(42)
    palette = rng.integers(50, 245, size=(1000, 3), dtype=np.uint8)
    k5 = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (5, 5))
    k3 = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (3, 3))

    audit_rows = []
    qc_thumbs = []

    for jf in sorted(src.glob("*.json")):
        data = json.loads(jf.read_text(encoding="utf-8"))
        stem = jf.stem
        img_path = src / f"{stem}.png"
        img = cv2.imread(str(img_path), cv2.IMREAD_COLOR)
        h, w = img.shape[:2]

        inst_mask = np.zeros((h, w), dtype=np.uint16)
        eroded_mask = np.zeros((h, w), dtype=np.uint8)
        boundary_mask = np.zeros((h, w), dtype=np.uint8)

        total_poly_area = 0
        overlap_px = 0
        areas = []

        ov = img.copy()
        color_layer = np.zeros_like(img)

        shapes = [s for s in data.get("shapes", []) if len(s.get("points", [])) >= 3]
        for idx, shape in enumerate(shapes, start=1):
            pts = np.round(np.array(shape["points"], dtype=np.float32)).astype(np.int32)
            single = np.zeros((h, w), dtype=np.uint8)
            cv2.fillPoly(single, [pts], 1)

            area = int(single.sum())
            areas.append(area)
            total_poly_area += area
            overlap_px += int(((inst_mask > 0) & (single > 0)).sum())
            inst_mask[single > 0] = idx

            # Erode setiap instance secara terpisah supaya tidak menyatu di pematang
            er = cv2.erode(single, k5, iterations=1)
            if int(er.sum()) < max(30, int(0.15 * area)):
                er = cv2.erode(single, k3, iterations=1)
            if int(er.sum()) == 0:
                er = single.copy()
            eroded_mask[er > 0] = 255

            cv2.polylines(boundary_mask, [pts], isClosed=True, color=255, thickness=2)

            col = tuple(int(c) for c in palette[idx % len(palette)])
            color_layer[single > 0] = col
            cv2.polylines(ov, [pts], isClosed=True, color=(255, 255, 255), thickness=1)

        sem_mask = ((inst_mask > 0) * 255).astype(np.uint8)

        # Blend overlay dan tulis ID di centroid tiap instance
        has_mask = inst_mask > 0
        ov[has_mask] = cv2.addWeighted(ov, 0.55, color_layer, 0.45, 0)[has_mask]
        for idx in range(1, len(shapes) + 1):
            ys, xs = np.where(inst_mask == idx)
            if len(xs) > 0:
                cx, cy = int(xs.mean()), int(ys.mean())
                cv2.putText(ov, str(idx), (cx - 8, cy + 4),
                            cv2.FONT_HERSHEY_SIMPLEX, 0.35, (0, 0, 0), 2, cv2.LINE_AA)
                cv2.putText(ov, str(idx), (cx - 8, cy + 4),
                            cv2.FONT_HERSHEY_SIMPLEX, 0.35, (255, 255, 255), 1, cv2.LINE_AA)

        cv2.imwrite(str(dst / "instance" / f"{stem}.png"), inst_mask)
        cv2.imwrite(str(dst / "semantic" / f"{stem}.png"), sem_mask)
        cv2.imwrite(str(dst / "eroded" / f"{stem}.png"), eroded_mask)
        cv2.imwrite(str(dst / "boundary" / f"{stem}.png"), boundary_mask)
        cv2.imwrite(str(dst / "qc_overlay" / f"{stem}.png"), ov)

        meta = log_rows[f"{stem}.png"]
        meta["manual_count"] = str(len(shapes))

        overlap_pct = round(100.0 * overlap_px / max(total_poly_area, 1), 2)
        audit_rows.append({
            "tile_name": f"{stem}.png",
            "location": meta["location"],
            "date": meta["date"],
            "split_spatial": meta["split_spatial"],
            "n_instances": len(shapes),
            "area_min_px": int(min(areas)),
            "area_median_px": int(np.median(areas)),
            "area_max_px": int(max(areas)),
            "fg_coverage_pct": round(100.0 * float((inst_mask > 0).mean()), 1),
            "overlap_px_pct": overlap_pct,
        })

        # Thumbnail untuk montage 3x5
        th = cv2.resize(ov, (320, 320), interpolation=cv2.INTER_AREA)
        bar = np.full((28, 320, 3), (20, 20, 20), dtype=np.uint8)
        cv2.putText(bar, f"{stem} (n={len(shapes)}, {meta['split_spatial']})", (6, 19),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.42, (255, 255, 255), 1, cv2.LINE_AA)
        qc_thumbs.append(np.vstack([bar, th]))

    with open(dst / "annotation_audit.csv", "w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=list(audit_rows[0].keys()))
        w.writeheader()
        w.writerows(audit_rows)

    with open(a.log, "w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=log_fields)
        w.writeheader()
        w.writerows(all_log)

    # Buat grid 3 baris x 5 kolom
    grid_rows = [np.hstack(qc_thumbs[i * 5:(i + 1) * 5]) for i in range(3)]
    cv2.imwrite(str(dst / "qc_all_15_tiles.png"), np.vstack(grid_rows))

    print(f"Tersimpan {len(audit_rows)} mask ke {dst}")
    print(f"Area min={min(r['area_min_px'] for r in audit_rows)}, "
          f"median_all={int(np.median([r['area_median_px'] for r in audit_rows]))}, "
          f"max={max(r['area_max_px'] for r in audit_rows)}")
    print(f"Max overlap antar poligon = {max(r['overlap_px_pct'] for r in audit_rows)}%")


if __name__ == "__main__":
    main()
