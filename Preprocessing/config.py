"""All preprocessing parameters live here. Lock these before any counting (Tahap 7)."""

CFG = {
    # denoise
    "median_k": 5,          # odd; use 3 if thin pematang start to vanish
    "gauss_k": 5,           # odd kernel size
    "gauss_sigma": 0,       # 0 = derived from kernel size
    "bil_d": 9,
    "bil_sigma_color": 75,
    "bil_sigma_space": 75,
    # contrast
    "clip": 2.0,
    "tile": 8,
    # sharpen
    "us_sigma": 1.0,
    "us_amount": 1.0,
    "lap_amount": 0.5,
}


def apply_overrides(**kwargs):
    """Update CFG values in-place when CLI overrides are provided."""
    for k, v in kwargs.items():
        if v is not None:
            if k not in CFG:
                raise KeyError(f"Unknown config key: {k}")
            CFG[k] = v
