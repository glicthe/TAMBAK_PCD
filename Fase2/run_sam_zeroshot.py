"""
Fase 2 (Langkah 7): Evaluasi baseline Segment Anything Model (SAM 2.1) zero-shot
pada seluruh variasi preprocessing A-F (15 tile beranotasi).
"""
import argparse
import csv
from pathlib import Path

import cv2
import numpy as np
import torch
from ultralytics import SAM
from ultralytics.models.sam import SAM2Predictor

from metrics_spatial import aggregate_metrics, evaluate_instance_mask

ROOT = Path(__file__).resolve().parents[1]


def build_predictor(weights_path: Path, imgsz: int = 1024, half: bool = True):
    sam_wrapper = SAM(str(weights_path))
    predictor = SAM2Predictor(
        overrides=dict(
            model=str(weights_path),
            imgsz=imgsz,
            half=half,
            device=0,
            retina_masks=True,
            verbose=False,
        )
    )
    predictor.setup_model(model=sam_wrapper.model)
    predictor.imgsz = (imgsz, imgsz)
    return predictor


def generate_masks_safe(predictor, img_bgr, points_stride=24, points_batch_size=8, conf_thres=0.80, stab=0.88):
    predictor.batch = (["tile.png"], [img_bgr], None)
    im = predictor.preprocess([img_bgr])
    with torch.inference_mode():
        out = predictor.generate(
            im,
            points_stride=points_stride,
            points_batch_size=points_batch_size,
            conf_thres=conf_thres,
            stability_score_thresh=stab,
        )
    pred_masks, pred_scores = out[0], out[1]
    masks_np = pred_masks.detach().cpu().numpy() if pred_masks is not None and len(pred_masks) else np.zeros((0, 512, 512), dtype=bool)
    scores_np = pred_scores.detach().cpu().numpy() if pred_scores is not None and len(pred_scores) else np.zeros((0,), dtype=np.float32)
    del im, out, pred_masks, pred_scores
    torch.cuda.empty_cache()
    return masks_np, scores_np


def masks_to_instance(masks_np: np.ndarray, target_hw=(512, 512), min_area=600, max_area=25000, max_overlap=0.45) -> np.ndarray:
    h, w = target_hw
    candidates = []
    for m in masks_np:
        bm = m > 0.5
        if bm.shape != (h, w):
            bm = cv2.resize(bm.astype(np.uint8), (w, h), interpolation=cv2.INTER_NEAREST) > 0
        area = int(bm.sum())
        if min_area <= area <= max_area:
            candidates.append((area, bm))

    # Urutkan dari terkecil ke terbesar agar petak individual diprioritaskan atas blok besar pembungkus
    candidates.sort(key=lambda x: x[0])

    inst = np.zeros((h, w), dtype=np.uint16)
    occupied = np.zeros((h, w), dtype=bool)
    next_id = 1
    for area, bm in candidates:
        inter = int(np.logical_and(bm, occupied).sum())
        if inter / float(area) >= max_overlap:
            continue
        new_px = np.logical_and(bm, ~occupied)
        if int(new_px.sum()) < min_area:
            continue
        inst[new_px] = next_id
        occupied[new_px] = True
        next_id += 1
    return inst


def render_overlay(img_bgr, pred_inst, gt_inst, title):
    rng = np.random.default_rng(7)
    palette = rng.integers(50, 240, size=(1000, 3), dtype=np.uint8)
    vis = img_bgr.copy()
    layer = np.zeros_like(vis)
    for pid in np.unique(pred_inst):
        if pid == 0:
            continue
        layer[pred_inst == pid] = palette[int(pid) % len(palette)]
    fg = pred_inst > 0
    vis[fg] = cv2.addWeighted(vis, 0.55, layer, 0.45, 0)[fg]
    for pid in np.unique(pred_inst):
        if pid == 0:
            continue
        cnts, _ = cv2.findContours((pred_inst == pid).astype(np.uint8), cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
        cv2.drawContours(vis, cnts, -1, (0, 255, 255), 1)
    gt_cnts, _ = cv2.findContours((gt_inst > 0).astype(np.uint8), cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    # Tidak menumpuk GT outline supaya tetap bersih; tambahkan banner informasi
    bar = np.full((32, vis.shape[1], 3), (20, 20, 20), dtype=np.uint8)
    cv2.putText(bar, title, (8, 22), cv2.FONT_HERSHEY_SIMPLEX, 0.45, (255, 255, 255), 1, cv2.LINE_AA)
    return np.vstack([bar, vis])


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--prepro", default=str(ROOT / "dataset_v2_prepro_median3"))
    p.add_argument("--masks", default=str(ROOT / "dataset_v2_masks" / "instance"))
    p.add_argument("--log", default=str(ROOT / "log_dataset_v2.csv"))
    p.add_argument("--dst", default=str(ROOT / "results_v2_sam"))
    p.add_argument("--flows", default="ABCDEF")
    p.add_argument("--points-stride", type=int, default=24)
    p.add_argument("--points-batch", type=int, default=8)
    p.add_argument("--model", default="sam2.1_t.pt")
    p.add_argument("--test-one", action="store_true")
    a = p.parse_args()

    dst = Path(a.dst)
    w_dir = dst / "weights"
    w_dir.mkdir(parents=True, exist_ok=True)
    vis_dir = dst / "vis"
    vis_dir.mkdir(parents=True, exist_ok=True)
    pm_dir = dst / "pred_masks"
    pm_dir.mkdir(parents=True, exist_ok=True)

    chosen_model = None
    predictor = None
    sample_path = Path(a.prepro) / "A" / "A_galis_blok1_08052023_r1c4.png"
    sample_img = cv2.imread(str(sample_path), cv2.IMREAD_COLOR)

    candidates = [a.model] if a.model != "auto" else ["sam2.1_b.pt", "sam2.1_t.pt"]
    for mname in candidates:
        wp = w_dir / mname
        model_arg = wp if wp.exists() else Path(mname)
        try:
            pred = build_predictor(model_arg, imgsz=1024, half=True)
            masks_np, _ = generate_masks_safe(pred, sample_img, a.points_stride, a.points_batch)
            if not wp.exists() and Path(mname).exists():
                Path(mname).replace(wp)
            inst = masks_to_instance(masks_np)
            n_obj = len(np.unique(inst)) - 1
            vram = round(torch.cuda.max_memory_allocated() / 1e6, 1)
            print(f"[SAM INIT OK] model={mname}, raw_masks={len(masks_np)}, filtered_petak={n_obj}, peak_vram={vram} MB")
            chosen_model = mname
            predictor = pred
            break
        except RuntimeError as e:
            print(f"[SAM WARN] {mname} gagal: {e}")
            predictor = None
            torch.cuda.empty_cache()

    if predictor is None:
        raise SystemExit("Semua model SAM gagal dijalankan di CUDA.")

    if a.test_one:
        gt = cv2.imread(str(Path(a.masks) / "galis_blok1_08052023_r1c4.png"), cv2.IMREAD_UNCHANGED)
        m = evaluate_instance_mask(inst, gt)
        print("Test-one metrics:", m)
        return

    meta = {}
    with open(a.log, newline="", encoding="utf-8") as fh:
        for r in csv.DictReader(fh):
            if r["selected_for_labelme"] == "yes":
                meta[r["tile_name"]] = r

    rows = []
    for flow in a.flows:
        (pm_dir / flow).mkdir(parents=True, exist_ok=True)
        for tile_name, info in sorted(meta.items()):
            stem = Path(tile_name).stem
            img_path = Path(a.prepro) / flow / f"{flow}_{tile_name}"
            img_bgr = cv2.imread(str(img_path), cv2.IMREAD_COLOR)
            gt_inst = cv2.imread(str(Path(a.masks) / f"{stem}.png"), cv2.IMREAD_UNCHANGED)

            masks_np, _ = generate_masks_safe(predictor, img_bgr, a.points_stride, a.points_batch)
            pred_inst = masks_to_instance(masks_np)
            cv2.imwrite(str(pm_dir / flow / f"{stem}.png"), pred_inst)

            m = evaluate_instance_mask(pred_inst, gt_inst, iou_thr=0.5)
            cond = "berkabut" if info["date"] == "03052020" else "cerah"
            rows.append({
                "model": chosen_model,
                "flow": flow,
                "tile_name": tile_name,
                "location": info["location"],
                "date": info["date"],
                "condition": cond,
                "split_spatial": info["split_spatial"],
                "raw_sam_masks": int(len(masks_np)),
                **m,
            })

            if info["split_spatial"] == "test":
                ov = render_overlay(
                    img_bgr,
                    pred_inst,
                    gt_inst,
                    f"SAM ({chosen_model}) {flow} | F1={m['f1']:.2f} IoU={m['pixel_iou']:.2f} {m['pred_count']}/{m['gt_count']}",
                )
                cv2.imwrite(str(vis_dir / f"{flow}_{stem}.png"), ov)
        print(f"SAM selesai flow {flow} ({len(meta)} tile)")

    def write_csv(path, data):
        with open(path, "w", newline="", encoding="utf-8") as fh:
            w = csv.DictWriter(fh, fieldnames=list(data[0].keys()))
            w.writeheader()
            w.writerows(data)

    write_csv(dst / "sam_per_tile.csv", rows)
    summ_all = aggregate_metrics(rows, ("flow",))
    write_csv(dst / "sam_summary_all.csv", summ_all)
    summ_test = aggregate_metrics([r for r in rows if r["split_spatial"] == "test"], ("flow",))
    write_csv(dst / "sam_summary_test.csv", summ_test)

    cond_rows = aggregate_metrics(rows, ("condition", "flow")) + aggregate_metrics(rows, ("location", "flow"))
    # Normalisasi keys untuk CSV gabungan
    by_cond = []
    for r in aggregate_metrics(rows, ("condition", "flow")):
        by_cond.append({"group_type": "condition", "group": r["condition"], **{k: v for k, v in r.items() if k != "condition"}})
    for r in aggregate_metrics(rows, ("location", "flow")):
        by_cond.append({"group_type": "location", "group": r["location"], **{k: v for k, v in r.items() if k != "location"}})
    write_csv(dst / "sam_by_condition.csv", by_cond)

    print("\n=== SAM Zero-Shot Overall (15 tiles) ===")
    for s in summ_all:
        print(f"  Flow {s['flow']}: IoU={s['pixel_iou']:.4f} F1={s['f1']:.4f} PQ={s['pq']:.4f} MAE={s['mae']:.2f} MAPE={s['mape']:.2f}% Bias={s['bias']:+.2f}")


if __name__ == "__main__":
    main()
