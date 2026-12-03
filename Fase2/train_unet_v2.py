"""
Fase 2 (Langkah 8): Pelatihan & evaluasi ResNet34-U-Net 2-channel (interior + full)
+ Watershed pada setiap alur preprocessing A-F dengan split spasial murni (0% overlap).
"""
import argparse
import csv
import random
from pathlib import Path

import cv2
import numpy as np
import torch
import torch.nn as nn
import torch.nn.functional as F
from skimage.segmentation import watershed
from torchvision.models import ResNet34_Weights, resnet34

from metrics_spatial import aggregate_metrics, evaluate_instance_mask

ROOT = Path(__file__).resolve().parents[1]
IMAGENET_MEAN = np.array([0.485, 0.456, 0.406], dtype=np.float32)
IMAGENET_STD = np.array([0.229, 0.224, 0.225], dtype=np.float32)


def set_seed(seed=42):
    random.seed(seed)
    np.random.seed(seed)
    torch.manual_seed(seed)
    torch.cuda.manual_seed_all(seed)


class DecoderBlock(nn.Module):
    def __init__(self, in_ch, skip_ch, out_ch):
        super().__init__()
        self.conv1 = nn.Conv2d(in_ch + skip_ch, out_ch, 3, padding=1, bias=False)
        self.bn1 = nn.BatchNorm2d(out_ch)
        self.conv2 = nn.Conv2d(out_ch, out_ch, 3, padding=1, bias=False)
        self.bn2 = nn.BatchNorm2d(out_ch)

    def forward(self, x, skip=None):
        x = F.interpolate(x, scale_factor=2, mode="bilinear", align_corners=False)
        if skip is not None:
            if x.shape[-2:] != skip.shape[-2:]:
                x = F.interpolate(x, size=skip.shape[-2:], mode="bilinear", align_corners=False)
            x = torch.cat([x, skip], dim=1)
        x = F.relu(self.bn1(self.conv1(x)), inplace=True)
        x = F.relu(self.bn2(self.conv2(x)), inplace=True)
        return x


class ResNet34UNet(nn.Module):
    def __init__(self, out_channels=2):
        super().__init__()
        enc = resnet34(weights=ResNet34_Weights.DEFAULT)
        self.stem = nn.Sequential(enc.conv1, enc.bn1, enc.relu)  # 64, H/2
        self.pool = enc.maxpool                                   # 64, H/4
        self.enc1 = enc.layer1                                    # 64, H/4
        self.enc2 = enc.layer2                                    # 128, H/8
        self.enc3 = enc.layer3                                    # 256, H/16
        self.enc4 = enc.layer4                                    # 512, H/32

        self.dec4 = DecoderBlock(512, 256, 256)                   # H/16
        self.dec3 = DecoderBlock(256, 128, 128)                   # H/8
        self.dec2 = DecoderBlock(128, 64, 64)                     # H/4
        self.dec1 = DecoderBlock(64, 64, 64)                      # H/2
        self.dec0 = DecoderBlock(64, 0, 32)                       # H
        self.head = nn.Conv2d(32, out_channels, kernel_size=1)

    def forward(self, x):
        s0 = self.stem(x)
        s1 = self.enc1(self.pool(s0))
        s2 = self.enc2(s1)
        s3 = self.enc3(s2)
        s4 = self.enc4(s3)

        d = self.dec4(s4, s3)
        d = self.dec3(d, s2)
        d = self.dec2(d, s1)
        d = self.dec1(d, s0)
        d = self.dec0(d, None)
        return self.head(d)


def bce_dice_loss(logits, targets):
    bce = F.binary_cross_entropy_with_logits(logits, targets)
    probs = torch.sigmoid(logits)
    inter = (probs * targets).sum(dim=(2, 3))
    denom = probs.sum(dim=(2, 3)) + targets.sum(dim=(2, 3)) + 1e-6
    dice = 1.0 - (2.0 * inter + 1e-6) / denom
    return 0.5 * bce + 0.5 * dice.mean()


def normalize_img(bgr: np.ndarray) -> np.ndarray:
    rgb = cv2.cvtColor(bgr, cv2.COLOR_BGR2RGB).astype(np.float32) / 255.0
    rgb = (rgb - IMAGENET_MEAN) / IMAGENET_STD
    return np.transpose(rgb, (2, 0, 1))


def random_augment_patch(img_bgr, er_mask, full_mask, rng, crop_size=256):
    h, w = img_bgr.shape[:2]
    # Sedikit scale & rotasi halus hanya geometris (tanpa gangguan kontras/warna)
    if rng.random() < 0.7:
        angle = float(rng.uniform(-10.0, 10.0))
        scale = float(rng.uniform(0.9, 1.1))
        M = cv2.getRotationMatrix2D((w / 2.0, h / 2.0), angle, scale)
        img_bgr = cv2.warpAffine(img_bgr, M, (w, h), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_REFLECT_101)
        er_mask = cv2.warpAffine(er_mask, M, (w, h), flags=cv2.INTER_NEAREST, borderMode=cv2.BORDER_REFLECT_101)
        full_mask = cv2.warpAffine(full_mask, M, (w, h), flags=cv2.INTER_NEAREST, borderMode=cv2.BORDER_REFLECT_101)

    y = int(rng.integers(0, h - crop_size + 1))
    x = int(rng.integers(0, w - crop_size + 1))
    img_p = img_bgr[y:y + crop_size, x:x + crop_size]
    er_p = er_mask[y:y + crop_size, x:x + crop_size]
    full_p = full_mask[y:y + crop_size, x:x + crop_size]

    if rng.random() < 0.5:
        img_p = np.ascontiguousarray(img_p[:, ::-1])
        er_p = np.ascontiguousarray(er_p[:, ::-1])
        full_p = np.ascontiguousarray(full_p[:, ::-1])
    if rng.random() < 0.5:
        img_p = np.ascontiguousarray(img_p[::-1, :])
        er_p = np.ascontiguousarray(er_p[::-1, :])
        full_p = np.ascontiguousarray(full_p[::-1, :])
    k = int(rng.integers(0, 4))
    if k > 0:
        img_p = np.ascontiguousarray(np.rot90(img_p, k))
        er_p = np.ascontiguousarray(np.rot90(er_p, k))
        full_p = np.ascontiguousarray(np.rot90(full_p, k))

    x_t = torch.from_numpy(normalize_img(img_p))
    y_t = torch.stack([
        torch.from_numpy((er_p > 127).astype(np.float32)),
        torch.from_numpy((full_p > 127).astype(np.float32)),
    ], dim=0)
    return x_t, y_t


def probs_to_instances(prob_interior: np.ndarray, prob_full: np.ndarray, seed_thr=0.5, full_thr=0.5, min_seed=150, min_inst=400) -> np.ndarray:
    seed_bin = (prob_interior > seed_thr).astype(np.uint8)
    full_bin = prob_full > full_thr

    n_comp, markers, stats, _ = cv2.connectedComponentsWithStats(seed_bin, connectivity=4)
    clean_markers = np.zeros_like(markers, dtype=np.int32)
    nxt = 1
    for i in range(1, n_comp):
        if stats[i, cv2.CC_STAT_AREA] >= min_seed:
            clean_markers[markers == i] = nxt
            nxt += 1

    if nxt == 1:
        return np.zeros(prob_full.shape, dtype=np.uint16)

    ws = watershed(-prob_full, clean_markers, mask=full_bin)
    inst = np.zeros(prob_full.shape, dtype=np.uint16)
    out_id = 1
    for pid in range(1, nxt):
        m = ws == pid
        if int(m.sum()) >= min_inst:
            inst[m] = out_id
            out_id += 1
    return inst


def predict_tile(model, img_bgr, device):
    model.eval()
    x = torch.from_numpy(normalize_img(img_bgr)).unsqueeze(0).to(device)
    with torch.inference_mode(), torch.amp.autocast("cuda"):
        logits = model(x)
        probs = torch.sigmoid(logits)[0].float().cpu().numpy()
    return probs_to_instances(probs[0], probs[1])


def load_flow_split(prepro_dir: Path, masks_dir: Path, meta: dict, flow: str):
    items = {"train": [], "val": [], "test": []}
    for tile_name, info in sorted(meta.items()):
        stem = Path(tile_name).stem
        img = cv2.imread(str(prepro_dir / flow / f"{flow}_{tile_name}"), cv2.IMREAD_COLOR)
        er = np.squeeze(cv2.imread(str(masks_dir / "eroded" / f"{stem}.png"), cv2.IMREAD_GRAYSCALE))
        sem = np.squeeze(cv2.imread(str(masks_dir / "semantic" / f"{stem}.png"), cv2.IMREAD_GRAYSCALE))
        gt = np.squeeze(cv2.imread(str(masks_dir / "instance" / f"{stem}.png"), cv2.IMREAD_UNCHANGED))
        items[info["split_spatial"]].append({
            "tile_name": tile_name,
            "stem": stem,
            "info": info,
            "img": img,
            "er": er,
            "sem": sem,
            "gt": gt,
        })
    return items


def eval_items(model, items, device, flow, save_mask_dir=None):
    rows = []
    for it in items:
        pred_inst = predict_tile(model, it["img"], device)
        if save_mask_dir is not None:
            cv2.imwrite(str(save_mask_dir / f"{it['stem']}.png"), pred_inst)
        m = evaluate_instance_mask(pred_inst, it["gt"], iou_thr=0.5)
        cond = "berkabut" if it["info"]["date"] == "03052020" else "cerah"
        rows.append({
            "flow": flow,
            "tile_name": it["tile_name"],
            "location": it["info"]["location"],
            "date": it["info"]["date"],
            "condition": cond,
            "split_spatial": it["info"]["split_spatial"],
            **m,
        })
    return rows


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--prepro", default=str(ROOT / "dataset_v2_prepro_median3"))
    p.add_argument("--masks", default=str(ROOT / "dataset_v2_masks"))
    p.add_argument("--log", default=str(ROOT / "log_dataset_v2.csv"))
    p.add_argument("--dst", default=str(ROOT / "results_v2_unet"))
    p.add_argument("--flows", default="ABCDEF")
    p.add_argument("--epochs", type=int, default=60)
    p.add_argument("--patches-per-tile", type=int, default=16)
    p.add_argument("--batch-size", type=int, default=8)
    p.add_argument("--lr", type=float, default=3e-4)
    p.add_argument("--resume-existing", action="store_true")
    a = p.parse_args()

    device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
    dst = Path(a.dst)
    ckpt_dir = dst / "checkpoints"
    pm_dir = dst / "pred_masks"
    ckpt_dir.mkdir(parents=True, exist_ok=True)
    pm_dir.mkdir(parents=True, exist_ok=True)

    meta = {}
    with open(a.log, newline="", encoding="utf-8") as fh:
        for r in csv.DictReader(fh):
            if r["selected_for_labelme"] == "yes":
                meta[r["tile_name"]] = r

    history = []
    val_rows_all = []
    test_rows_all = []

    for flow in a.flows:
        set_seed(42)
        rng = np.random.default_rng(42)
        splits = load_flow_split(Path(a.prepro), Path(a.masks), meta, flow)
        train_items, val_items, test_items = splits["train"], splits["val"], splits["test"]

        model = ResNet34UNet(out_channels=2).to(device)
        best_ckpt = ckpt_dir / f"best_{flow}.pt"
        flow_pm_dir = pm_dir / flow
        already_done = (
            a.resume_existing
            and best_ckpt.exists()
            and flow_pm_dir.exists()
            and len(list(flow_pm_dir.glob("*.png"))) >= (len(val_items) + len(test_items))
        )

        best_score = (-1.0, -1.0)
        best_epoch = 0

        if not already_done:
            opt = torch.optim.AdamW(model.parameters(), lr=a.lr, weight_decay=1e-4)
            sched = torch.optim.lr_scheduler.CosineAnnealingLR(opt, T_max=a.epochs)
            scaler = torch.amp.GradScaler("cuda")

            for ep in range(1, a.epochs + 1):
                model.train()
                xs, ys = [], []
                for it in train_items:
                    for _ in range(a.patches_per_tile):
                        xp, yp = random_augment_patch(it["img"], it["er"], it["sem"], rng, crop_size=256)
                        xs.append(xp)
                        ys.append(yp)

                perm = rng.permutation(len(xs))
                ep_loss = 0.0
                n_steps = 0
                for start in range(0, len(xs), a.batch_size):
                    idx = perm[start:start + a.batch_size]
                    bx = torch.stack([xs[i] for i in idx]).to(device, non_blocking=True)
                    by = torch.stack([ys[i] for i in idx]).to(device, non_blocking=True)

                    opt.zero_grad(set_to_none=True)
                    with torch.amp.autocast("cuda"):
                        logits = model(bx)
                        loss_int = bce_dice_loss(logits[:, 0:1], by[:, 0:1])
                        loss_full = bce_dice_loss(logits[:, 1:2], by[:, 1:2])
                        loss = 1.2 * loss_int + 1.0 * loss_full

                    scaler.scale(loss).backward()
                    scaler.step(opt)
                    scaler.update()
                    ep_loss += float(loss.item())
                    n_steps += 1

                sched.step()
                mean_loss = ep_loss / max(n_steps, 1)

                if ep % 5 == 0 or ep == a.epochs:
                    v_rows = eval_items(model, val_items, device, flow)
                    v_f1 = float(np.mean([r["f1"] for r in v_rows]))
                    v_iou = float(np.mean([r["pixel_iou"] for r in v_rows]))
                    history.append({
                        "flow": flow,
                        "epoch": ep,
                        "train_loss": round(mean_loss, 4),
                        "val_f1": round(v_f1, 4),
                        "val_pixel_iou": round(v_iou, 4),
                    })
                    score = (v_f1, v_iou)
                    if score > best_score:
                        best_score = score
                        best_epoch = ep
                        torch.save(model.state_dict(), best_ckpt)
                    if ep % 20 == 0 or ep == a.epochs:
                        print(f"  [Flow {flow} ep={ep:2d}] loss={mean_loss:.4f} val_F1={v_f1:.4f} val_IoU={v_iou:.4f}", flush=True)

            del opt, sched, scaler
        else:
            print(f"[UNet Flow {flow}] Memuat checkpoint tersimpan ({best_ckpt.name})...", flush=True)

        # Evaluasi checkpoint terbaik pada val dan test
        model.load_state_dict(torch.load(best_ckpt, map_location=device, weights_only=True))
        flow_pm_dir.mkdir(parents=True, exist_ok=True)
        v_best = eval_items(model, val_items, device, flow, save_mask_dir=flow_pm_dir)
        t_best = eval_items(model, test_items, device, flow, save_mask_dir=flow_pm_dir)
        val_rows_all.extend(v_best)
        test_rows_all.extend(t_best)

        vf1 = float(np.mean([r["f1"] for r in v_best]))
        viou = float(np.mean([r["pixel_iou"] for r in v_best]))
        tf1 = float(np.mean([r["f1"] for r in t_best]))
        tiou = float(np.mean([r["pixel_iou"] for r in t_best]))
        tmape = float(np.mean([r["pct_err"] for r in t_best]))
        print(f"[UNet Flow {flow}] best_ep={best_epoch:2d} | val F1={vf1:.4f} IoU={viou:.4f} | test F1={tf1:.4f} IoU={tiou:.4f} MAPE={tmape:.2f}%", flush=True)

        del model
        torch.cuda.empty_cache()

    def write_csv(path, data):
        if not data:
            return
        with open(path, "w", newline="", encoding="utf-8") as fh:
            w = csv.DictWriter(fh, fieldnames=list(data[0].keys()))
            w.writeheader()
            w.writerows(data)

    write_csv(dst / "training_history.csv", history)
    write_csv(dst / "unet_val_per_tile.csv", val_rows_all)
    write_csv(dst / "unet_test_per_tile.csv", test_rows_all)
    write_csv(dst / "unet_val_summary.csv", aggregate_metrics(val_rows_all, ("flow",)))
    write_csv(dst / "unet_test_summary.csv", aggregate_metrics(test_rows_all, ("flow",)))

    eval6 = val_rows_all + test_rows_all
    write_csv(dst / "unet_eval6_summary.csv", aggregate_metrics(eval6, ("flow",)))
    cond_rows = []
    for r in aggregate_metrics(eval6, ("condition", "flow")):
        cond_rows.append({"group_type": "condition", "group": r["condition"], **{k: v for k, v in r.items() if k != "condition"}})
    for r in aggregate_metrics(eval6, ("location", "flow")):
        cond_rows.append({"group_type": "location", "group": r["location"], **{k: v for k, v in r.items() if k != "location"}})
    write_csv(dst / "unet_eval6_by_condition.csv", cond_rows)


if __name__ == "__main__":
    main()
