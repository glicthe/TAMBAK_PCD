"""
Fase 2 (Langkah 6.2): Generate variasi preprocessing A-F untuk 15 tile beranotasi
menggunakan pipeline Preprocessing/flows.py & config.py.
"""
import argparse
import sys
from pathlib import Path

import cv2

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "Preprocessing"))
from config import CFG, apply_overrides  # noqa: E402
from flows import DENOISERS, make_flows  # noqa: E402


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--src", default=str(ROOT / "dataset_v2_to_annotate"))
    p.add_argument("--dst", required=True)
    p.add_argument("--flows", default="ABCDEF")
    p.add_argument("--denoise", default="median", choices=list(DENOISERS))
    p.add_argument("--median-k", type=int, default=None)
    a = p.parse_args()

    apply_overrides(median_k=a.median_k)
    flows = make_flows(a.denoise)
    src = Path(a.src)
    dst = Path(a.dst)

    imgs = sorted(src.glob("*.png"))
    if not imgs:
        raise SystemExit(f"Tidak ada PNG di {src}")

    for k in a.flows:
        (dst / k).mkdir(parents=True, exist_ok=True)

    for f in imgs:
        img = cv2.imread(str(f), cv2.IMREAD_COLOR)
        for k in a.flows:
            cv2.imwrite(str(dst / k / f"{k}_{f.name}"), flows[k](img))

    (dst / "denoise.txt").write_text(
        f"denoise={a.denoise}\nflows={a.flows}\nmedian_k={CFG['median_k']}\n",
        encoding="utf-8",
    )
    print(f"{len(imgs)} tiles x {len(a.flows)} flows -> {dst} (median_k={CFG['median_k']})")


if __name__ == "__main__":
    main()
