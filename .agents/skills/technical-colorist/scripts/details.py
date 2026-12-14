"""Local comparison notes based on the actual preview frame."""


def describe(report, second):
    info, grade, preset = report["metadata"], report["grade"], report["preset"]
    camera = info.get("dji", {})
    log = grade["profile"] == "log"
    profile = ("Log · The camera encodes tones on a logarithmic curve. The input LUT maps them to Rec.709."
               if log else "Rec.709 · Treat the source as SDR display footage. No Log conversion.")
    fields = "   ·   ".join(f"{label} {camera.get(key, 'unknown')}" for label, key in [
        ("Camera", "CameraModel"), ("recorded gamma", "ColorGammaSxS"), ("lens", "LensType"),
        ("exposure index", "ExposureIndexAsa"), ("WB (K)", "WhiteBalanceKelvin"),
        ("tint (CC)", "WhiteBalanceTintCc")])
    tags = "   ·   ".join(f"{key} {info.get('color_'+key, 'unknown')}"
                          for key in ("primaries", "transfer", "space", "range"))
    metrics = report["preview_metrics"]
    changes = []
    for key, label in [("median_luma", "median brightness"), ("median_saturation", "median saturation"),
                       ("p05_luma", "shadows"), ("p95_luma", "highlights")]:
        a, b = (metrics[side][key] for side in ("before", "after"))
        changes.append(f"{label} {a:.1%} → {b:.1%}")
    gamma = grade["gamma"]
    effect = "lifts midtones" if gamma < 1 else "darkens midtones" if gamma > 1 else "unchanged midtones at gamma stage"
    tone = {"teal_orange": "cooler shadows and warmer highlights", "warm_film": "warmer midtones",
            "cool_film": "cooler midtones", "sepia": "brown-tinted monochrome"}.get(preset.get("tone"), "no tint added")
    wb = "disabled by look" if not preset.get("auto_wb", True) else "requested" if grade["auto_wb"] else "off"
    look = grade["look"]
    if look and look["role"] == "combined":
        chain = f"Parallel from original · {grade['input_lut']} and {look['path']} ({grade['intensity']:.0%}) → {grade['style']}"
    else:
        chain = f"{grade['input_lut'] or 'No input LUT'} → {grade['style']}"
        if look:
            chain += f" → {look['path']} ({grade['intensity']:.0%})"
    return "\n".join([
        f"Confirmed input · {profile}", fields,
        f"{info['width']} × {info['height']} · {info['fps']:.3f} fps · {info.get('codec_name')} "
        f"{info.get('profile', '')} · {info.get('pix_fmt')} · {tags}",
        f"Applied · {chain} → grade.cube ({grade['grid_size']}³)",
        f"Gamma {gamma} ({effect}) · WB {wb} · RGB gains {grade['rgb_gain']} · "
        f"contrast ×{preset.get('contrast', 1)} · saturation ×{preset.get('saturation', 1)} · "
        f"{tone}",
        f"Frame at {second:.2f}s · " + "   ·   ".join(changes)])
