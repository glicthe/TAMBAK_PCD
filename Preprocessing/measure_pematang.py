"""
Langkah 2: Pengukuran lebar pematang aktual (FWHM dalam piksel) dan
visualisasi profil intensitas 1D lintas filter denoising.

Penggunaan (dari folder Preprocessing):
  python measure_pematang.py "../GALIS_UDAH_DIPOTONG" "../PADEMAWU_UDAH_DIPOTONG" --dst ../analisis_pematang
  python measure_pematang.py "../GALIS_UDAH_DIPOTONG" "../PADEMAWU_UDAH_DIPOTONG" --dst ../analisis_pematang --samples pademawu_22082022_03.png galis_08052023_02.png pademawu_03052020_01.png
"""
import argparse
import csv
import re
from pathlib import Path

import cv2
import numpy as np
from scipy.signal import find_peaks, peak_widths

TILE_RE = re.compile(r"^[a-z]+_\d{8}_\d{2}\.png$", re.IGNORECASE)

FILTER_SPECS = [
    ("Raw (A)",       lambda x: x,                                  (30, 30, 30)),
    ("Median 3x3",    lambda x: cv2.medianBlur(x, 3),               (200, 100, 0)),
    ("Median 5x5",    lambda x: cv2.medianBlur(x, 5),               (0, 0, 220)),
    ("Bilateral s25", lambda x: cv2.bilateralFilter(x, 9, 25, 25),  (0, 160, 0)),
    ("Bilateral s75", lambda x: cv2.bilateralFilter(x, 9, 75, 75),  (180, 0, 180)),
    ("Gaussian 5x5",  lambda x: cv2.GaussianBlur(x, (5, 5), 0),     (0, 140, 230)),
]


def measure_tile_widths(bgr):
    gray = cv2.cvtColor(bgr, cv2.COLOR_BGR2GRAY).astype(np.float32)
    prom = max(8.0, 0.35 * float(gray.std()))
    widths = []
    for pos in range(25, gray.shape[0] - 25, 20):
        for line in (gray[pos, :], gray[:, pos]):
            peaks, _ = find_peaks(line, prominence=prom, distance=5)
            if len(peaks) > 0:
                w = peak_widths(line, peaks, rel_height=0.5)[0]
                widths.extend(w[(w >= 1.0) & (w <= 15.0)])
    arr = np.array(widths, dtype=np.float64)
    if len(arr) == 0:
        return None
    p25, med, p75 = np.percentile(arr, [25, 50, 75])
    return {
        "n_peaks": int(len(arr)),
        "gray_mean": round(float(gray.mean()), 2),
        "gray_std": round(float(gray.std()), 2),
        "width_median_px": round(float(med), 2),
        "width_iqr_low_px": round(float(p25), 2),
        "width_iqr_high_px": round(float(p75), 2),
        "pct_le_3px": round(100.0 * float(np.mean(arr <= 3.0)), 1),
        "pct_le_5px": round(100.0 * float(np.mean(arr <= 5.0)), 1),
    }


def select_best_scanline(crop_gray, global_std):
    s = crop_gray.shape[0]
    prom = max(8.0, 0.35 * global_std)
    best_r, best_score = s // 2, -1.0
    for r in range(16, s - 16):
        line = crop_gray[r, :]
        peaks, props = find_peaks(line, prominence=prom, distance=5)
        score = float(len(peaks)) + (0.01 * float(np.sum(props["prominences"])) if len(peaks) else 0.0)
        if score > best_score:
            best_score = score
            best_r = r
    return best_r


def render_profile_figure(bgr, tile_name, crop_xy=(192, 192), crop_size=128):
    x, y = crop_xy
    s = crop_size
    zoom = 3
    panel_w = s * zoom  # 384 px per panel

    raw_gray = cv2.cvtColor(bgr, cv2.COLOR_BGR2GRAY).astype(np.float32)
    scan_r = select_best_scanline(raw_gray[y:y + s, x:x + s], float(raw_gray.std()))

    # Baris atas: 6 panel zoom 3x (2 baris x 3 kolom)
    panels = []
    profiles = {}
    for name, fn, color in FILTER_SPECS:
        out = fn(bgr)
        crop = out[y:y + s, x:x + s]
        crop_gray = cv2.cvtColor(crop, cv2.COLOR_BGR2GRAY).astype(np.float32)
        profiles[name] = (crop_gray[scan_r, :], color)

        vis = cv2.resize(crop, (panel_w, panel_w), interpolation=cv2.INTER_NEAREST)
        line_y = scan_r * zoom + zoom // 2
        cv2.line(vis, (0, line_y), (panel_w - 1, line_y), (0, 0, 255), 1)
        cv2.rectangle(vis, (0, 0), (panel_w, 30), (20, 20, 20), -1)
        cv2.putText(vis, name, (8, 22), cv2.FONT_HERSHEY_SIMPLEX, 0.65, (255, 255, 255), 2, cv2.LINE_AA)
        panels.append(vis)

    top_grid = np.vstack([
        np.hstack(panels[:3]),
        np.hstack(panels[3:]),
    ])
    total_w = top_grid.shape[1]  # 1152 px

    # Baris bawah: kanvas plot profil intensitas 1D
    plot_h = 360
    canvas = np.full((plot_h, total_w, 3), 255, dtype=np.uint8)
    ml, mr, mt, mb = 70, 240, 45, 45
    pw = total_w - ml - mr
    ph = plot_h - mt - mb

    # Rentang nilai Y
    all_vals = np.concatenate([v[0] for v in profiles.values()])
    vmin = max(0.0, float(np.floor(all_vals.min() / 10.0) * 10.0 - 5.0))
    vmax = min(255.0, float(np.ceil(all_vals.max() / 10.0) * 10.0 + 5.0))
    if vmax - vmin < 20.0:
        vmin, vmax = max(0.0, vmin - 10.0), min(255.0, vmax + 10.0)

    # Grid & sumbu
    cv2.rectangle(canvas, (ml, mt), (ml + pw, mt + ph), (120, 120, 120), 1)
    for tick in np.linspace(vmin, vmax, 6):
        py = int(mt + ph - (tick - vmin) / (vmax - vmin) * ph)
        cv2.line(canvas, (ml, py), (ml + pw, py), (230, 230, 230), 1)
        cv2.putText(canvas, f"{int(round(tick)):3d}", (ml - 45, py + 5),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.45, (60, 60, 60), 1, cv2.LINE_AA)

    for px_idx in range(0, s + 1, 16):
        px = int(ml + (px_idx / (s - 1)) * pw)
        cv2.line(canvas, (px, mt), (px, mt + ph), (235, 235, 235), 1)
        cv2.putText(canvas, str(px_idx), (px - 10, mt + ph + 20),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.45, (60, 60, 60), 1, cv2.LINE_AA)

    cv2.putText(
        canvas,
        f"Profil Intensitas 1D | {tile_name} | Crop=({x},{y},{s}x{s}) | Baris y={y + scan_r}",
        (ml, 26), cv2.FONT_HERSHEY_SIMPLEX, 0.6, (20, 20, 20), 2, cv2.LINE_AA,
    )
    cv2.putText(canvas, "Posisi Piksel (X relatif crop)", (ml + pw // 2 - 110, plot_h - 8),
                cv2.FONT_HERSHEY_SIMPLEX, 0.5, (40, 40, 40), 1, cv2.LINE_AA)

    # Plot kurva tiap filter + legenda & std garis
    raw_line = profiles["Raw (A)"][0]
    raw_std = max(float(np.std(raw_line)), 1e-6)
    ly = mt + 18
    for name, (line, color) in profiles.items():
        pts = []
        for i, val in enumerate(line):
            px = int(ml + (i / (s - 1)) * pw)
            py = int(mt + ph - (val - vmin) / (vmax - vmin) * ph)
            pts.append([px, py])
        thickness = 2 if name in ("Raw (A)", "Median 5x5", "Bilateral s75") else 1
        cv2.polylines(canvas, [np.array(pts, dtype=np.int32)], False, color, thickness, cv2.LINE_AA)

        # Legenda di sisi kanan
        ret_pct = 100.0 * float(np.std(line)) / raw_std
        lx = ml + pw + 18
        cv2.line(canvas, (lx, ly - 5), (lx + 24, ly - 5), color, thickness + 1)
        cv2.putText(canvas, f"{name} ({ret_pct:4.0f}%)", (lx + 32, ly),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.45, (30, 30, 30), 1, cv2.LINE_AA)
        ly += 30

    cv2.putText(canvas, "(%) = retensi std sinyal", (ml + pw + 18, ly + 10),
                cv2.FONT_HERSHEY_SIMPLEX, 0.4, (90, 90, 90), 1, cv2.LINE_AA)

    return np.vstack([top_grid, canvas])


def main():
    p = argparse.ArgumentParser()
    p.add_argument("src", nargs="+", help="Folder sumber tile (mis. ../GALIS_UDAH_DIPOTONG ../PADEMAWU_UDAH_DIPOTONG)")
    p.add_argument("--dst", required=True, help="Folder keluaran CSV dan gambar profil")
    p.add_argument(
        "--samples",
        nargs="+",
        default=["pademawu_22082022_03.png", "galis_08052023_02.png", "pademawu_03052020_01.png"],
        help="Daftar nama tile untuk dibuatkan panel zoom 3x + profil intensitas 1D",
    )
    a = p.parse_args()

    dst = Path(a.dst)
    dst.mkdir(parents=True, exist_ok=True)

    files = {}
    for s in a.src:
        for f in sorted(Path(s).rglob("*.png")):
            if TILE_RE.match(f.name):
                files[f.name] = f

    if not files:
        raise SystemExit("Tidak ada tile yang cocok dengan pola lokasi_DDMMYYYY_NN.png.")

    rows = []
    for name, path in sorted(files.items()):
        img = cv2.imread(str(path), cv2.IMREAD_COLOR)
        if img is None:
            continue
        stats = measure_tile_widths(img)
        if stats:
            loc, dt = name.split("_")[0], name.split("_")[1]
            rows.append({"tile": name, "location": loc, "date": dt, **stats})

    csv_path = dst / "pematang_widths_summary.csv"
    with open(csv_path, "w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=rows[0].keys())
        w.writeheader()
        w.writerows(rows)
    print(f"Tersimpan: {csv_path} ({len(rows)} tile)")

    # Ringkasan per lokasi
    for loc in sorted({r["location"] for r in rows}):
        sub = [r for r in rows if r["location"] == loc]
        med_w = float(np.median([r["width_median_px"] for r in sub]))
        p3 = float(np.mean([r["pct_le_3px"] for r in sub]))
        p5 = float(np.mean([r["pct_le_5px"] for r in sub]))
        print(f"  {loc:10s} (n={len(sub):2d}) | median lebar={med_w:.2f} px | rata-rata <=3px: {p3:5.1f}% | <=5px: {p5:5.1f}%")

    # Generate visualisasi profil untuk tile sampel
    for sample in a.samples:
        if sample not in files:
            print(f"Peringatan: sampel {sample} tidak ditemukan.")
            continue
        img = cv2.imread(str(files[sample]), cv2.IMREAD_COLOR)
        fig = render_profile_figure(img, sample)
        out_img = dst / f"profile_{sample}"
        cv2.imwrite(str(out_img), fig)
        print(f"Tersimpan: {out_img}")


if __name__ == "__main__":
    main()
