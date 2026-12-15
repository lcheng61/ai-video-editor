"""Run in a dedicated local environment. See docs/cinematic-models.md for credits."""

import json
import resource
import sys
from importlib.metadata import version
from pathlib import Path

import numpy as np


def vadb(pair, root):
    # VADB (Qiao et al., CC BY 4.0). Use timm's CLIP converter and CPU inference.
    import timm
    import torch
    from timm.models.vision_transformer import checkpoint_filter_fn
    from torchvision.transforms.functional import (
        InterpolationMode,
        center_crop,
        normalize,
        resize,
    )

    def load(name):
        return torch.load(root / name, map_location="cpu", weights_only=True)

    def predict(weights, keys, x):
        for key in keys:
            x = torch.nn.functional.linear(
                x, weights[key + ".weight"], weights[key + ".bias"]
            )
            if key != keys[-1]:
                x = x.relu()
        return x.item()

    torch.set_num_threads(2)
    model = timm.create_model(
        "vit_base_patch32_clip_quickgelu_224", pretrained=False, num_classes=512
    )
    state = load("encoder.pt")
    state = state.get("state_dict", state)
    visual = {
        k.removeprefix("module.").removeprefix("clip."): v
        for k, v in state.items()
        if "visual." in k
    }
    model.load_state_dict(checkpoint_filter_fn(visual, model), strict=True)
    del visual, state
    model.eval()
    total, general = load("overall.pth"), load("general.pth")
    out = {"versions": {k: version(k) for k in ("torch", "timm", "torchvision")}}
    with torch.inference_mode():
        for side, frames in zip(("original", "candidate"), pair):
            x = torch.from_numpy(frames).permute(0, 3, 1, 2)
            x = center_crop(
                resize(x, 224, InterpolationMode.BICUBIC, antialias=True), 224
            )
            x = normalize(
                x.clamp(0, 1),
                [0.48145466, 0.4578275, 0.40821073],
                [0.26862954, 0.26130258, 0.27577711],
            )
            feature = model(x).mean(dim=0)
            out[side] = {
                "overall": predict(
                    total,
                    ["feature_extractor.0", "feature_extractor.2", "regression_head"],
                    feature,
                )
            }
            for i, head in enumerate(
                (
                    "composition",
                    "shot_size",
                    "lighting",
                    "tone",
                    "color",
                    "depth_of_field",
                )
            ):
                out[side][head] = predict(
                    general, [f"branches.{i}.Mlp.{j}" for j in (0, 2, 4)], feature
                )
    return out


def qwen(pair, root, prompt):
    from mlx_vlm import generate, load
    from mlx_vlm.prompt_utils import apply_chat_template
    from mlx_vlm.utils import load_config
    from PIL import Image

    model, processor = load(str(root), trust_remote_code=False)
    text = apply_chat_template(processor, load_config(str(root)), prompt, num_images=2)
    sheets = [
        Image.fromarray(np.rint(np.concatenate(frames, axis=0) * 255).astype(np.uint8))
        for frames in pair
    ]
    out = {"versions": {k: version(k) for k in ("mlx", "mlx-vlm")}}
    for key, images in (("forward", sheets), ("reverse", sheets[::-1])):
        response = generate(
            model, processor, text, images, max_tokens=160, temperature=0, verbose=False
        )
        out[key] = json.loads(response.text.strip())
    return out


if __name__ == "__main__":
    name, folder, tmp = sys.argv[1:]
    dest = Path(tmp)
    data = np.load(dest / "frames.npy", allow_pickle=False)
    root = Path(folder) / name
    result = vadb(data, root) if name == "vadb" else qwen(data, root, sys.stdin.read())
    result["peak_rss_bytes"] = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss * (
        1 if sys.platform == "darwin" else 1024
    )
    (dest / (name + ".json")).write_text(json.dumps(result, allow_nan=False))
