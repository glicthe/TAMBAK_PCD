"""
Fase 2 (Langkah 6.3): Modul metrik evaluasi spasial & instance segmentation
(Pixel IoU, Dice, Instance Precision, Recall, F1@IoU, Panoptic Quality, serta MAE/MAPE/Bias).
"""
import numpy as np
from scipy.optimize import linear_sum_assignment


def evaluate_instance_mask(pred_inst: np.ndarray, gt_inst: np.ndarray, iou_thr: float = 0.5) -> dict:
    pred_inst = np.squeeze(np.asarray(pred_inst))
    gt_inst = np.squeeze(np.asarray(gt_inst))
    assert pred_inst.ndim == 2 and gt_inst.ndim == 2 and pred_inst.shape == gt_inst.shape, (
        f"Expected matching 2D masks, got {pred_inst.shape} vs {gt_inst.shape}"
    )
    pred_fg = pred_inst > 0
    gt_fg = gt_inst > 0
    inter_fg = int(np.logical_and(pred_fg, gt_fg).sum())
    union_fg = int(np.logical_or(pred_fg, gt_fg).sum())
    sum_fg = int(pred_fg.sum() + gt_fg.sum())

    pixel_iou = float(inter_fg / union_fg) if union_fg > 0 else 1.0
    pixel_dice = float(2.0 * inter_fg / sum_fg) if sum_fg > 0 else 1.0

    gt_ids = [int(i) for i in np.unique(gt_inst) if i > 0]
    pred_ids = [int(i) for i in np.unique(pred_inst) if i > 0]
    g_n, p_n = len(gt_ids), len(pred_ids)

    tp = 0
    matched_ious = []

    if g_n > 0 and p_n > 0:
        # Remap ke 1..g_n dan 1..p_n untuk histogram kontingensi O(H*W)
        gt_map = np.zeros(int(gt_inst.max()) + 1, dtype=np.int32)
        for idx, gid in enumerate(gt_ids, start=1):
            gt_map[gid] = idx
        pred_map = np.zeros(int(pred_inst.max()) + 1, dtype=np.int32)
        for idx, pid in enumerate(pred_ids, start=1):
            pred_map[pid] = idx

        g_rem = gt_map[gt_inst]
        p_rem = pred_map[pred_inst]

        gt_areas = np.bincount(g_rem.ravel(), minlength=g_n + 1)[1:]
        pred_areas = np.bincount(p_rem.ravel(), minlength=p_n + 1)[1:]

        pair_idx = g_rem.astype(np.int64) * (p_n + 1) + p_rem.astype(np.int64)
        inter_mat = np.bincount(pair_idx.ravel(), minlength=(g_n + 1) * (p_n + 1)).reshape(g_n + 1, p_n + 1)[1:, 1:]

        union_mat = gt_areas[:, None] + pred_areas[None, :] - inter_mat
        iou_mat = np.where(union_mat > 0, inter_mat / union_mat, 0.0)

        ri, ci = linear_sum_assignment(-iou_mat)
        for r, c in zip(ri, ci):
            val = float(iou_mat[r, c])
            if val >= iou_thr:
                tp += 1
                matched_ious.append(val)

    fp = p_n - tp
    fn = g_n - tp
    precision = float(tp / p_n) if p_n > 0 else (1.0 if g_n == 0 else 0.0)
    recall = float(tp / g_n) if g_n > 0 else (1.0 if p_n == 0 else 0.0)
    f1 = float(2.0 * precision * recall / (precision + recall)) if (precision + recall) > 0 else 0.0
    miou_matched = float(np.mean(matched_ious)) if matched_ious else 0.0
    pq = float(f1 * miou_matched)

    abs_err = abs(p_n - g_n)
    pct_err = float(100.0 * abs_err / g_n) if g_n > 0 else 0.0
    bias = p_n - g_n

    return {
        "gt_count": g_n,
        "pred_count": p_n,
        "tp": tp,
        "fp": fp,
        "fn": fn,
        "pixel_iou": round(pixel_iou, 4),
        "pixel_dice": round(pixel_dice, 4),
        "precision": round(precision, 4),
        "recall": round(recall, 4),
        "f1": round(f1, 4),
        "miou_matched": round(miou_matched, 4),
        "pq": round(pq, 4),
        "abs_err": abs_err,
        "pct_err": round(pct_err, 2),
        "bias": bias,
    }


def aggregate_metrics(rows: list[dict], group_keys=("flow",)) -> list[dict]:
    groups = {}
    for r in rows:
        gk = tuple(r[k] for k in group_keys)
        groups.setdefault(gk, []).append(r)

    out = []
    for gk, sel in sorted(groups.items()):
        row = {k: v for k, v in zip(group_keys, gk)}
        row["n"] = len(sel)
        row["pixel_iou"] = round(float(np.mean([x["pixel_iou"] for x in sel])), 4)
        row["pixel_dice"] = round(float(np.mean([x["pixel_dice"] for x in sel])), 4)
        row["precision"] = round(float(np.mean([x["precision"] for x in sel])), 4)
        row["recall"] = round(float(np.mean([x["recall"] for x in sel])), 4)
        row["f1"] = round(float(np.mean([x["f1"] for x in sel])), 4)
        row["pq"] = round(float(np.mean([x["pq"] for x in sel])), 4)
        row["mae"] = round(float(np.mean([x["abs_err"] for x in sel])), 2)
        row["mape"] = round(float(np.mean([x["pct_err"] for x in sel])), 2)
        row["bias"] = round(float(np.mean([x["bias"] for x in sel])), 2)
        out.append(row)
    return out


if __name__ == "__main__":
    import cv2
    from pathlib import Path
    gt_p = sorted((Path(__file__).resolve().parents[1] / "dataset_v2_masks" / "instance").glob("*.png"))[0]
    gt = cv2.imread(str(gt_p), cv2.IMREAD_UNCHANGED)
    res = evaluate_instance_mask(gt, gt)
    assert res["pixel_iou"] == 1.0 and res["f1"] == 1.0 and res["pq"] == 1.0 and res["abs_err"] == 0
    print("Unit test metrics_spatial OK:", res)
