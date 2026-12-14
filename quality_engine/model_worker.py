"""One offline PyTorch model per process, using the upstream inference modules."""

import contextlib
import json
import resource
import sys
import time
import types
from pathlib import Path

import numpy as np
import torch


def package(name, directory):
    # Limit imports to the needed architectures. Skip training, download and dataset initializers.
    module = types.ModuleType(name)
    module.__path__ = [str(directory)]
    sys.modules[name] = module


def load(root, key):
    filename = {"dover": "DOVER.pth", "fast": "fast-b.pth", "musiq": "musiq.pth"}[key]
    weights = torch.load(root / filename, map_location="cpu", weights_only=True)
    if key == "musiq":
        base = root / "iqa/pyiqa"
        package("pyiqa", base)
        for sub in ("utils", "archs", "data"):
            package("pyiqa." + sub, base / sub)
        from pyiqa.archs.musiq_arch import MUSIQ

        model = MUSIQ(pretrained=False)
    else:
        dover = key == "dover"
        package(
            "vqa", root / ("DOVER/dover/models" if dover else "fast/fastvqa/models")
        )
        from vqa.head import VQAHead
        from vqa.swin_backbone import SwinTransformer3D

        if dover:
            from vqa.conv_backbone import convnext_3d_tiny

            model = torch.nn.ModuleDict(
                {
                    "technical_backbone": SwinTransformer3D(),
                    "technical_head": VQAHead(),
                    "aesthetic_backbone": convnext_3d_tiny(pretrained=False),
                    "aesthetic_head": VQAHead(),
                }
            )
        else:
            model = torch.nn.ModuleDict(
                {"fragments_backbone": SwinTransformer3D(), "vqa_head": VQAHead()}
            )
            weights = weights["state_dict"]
    model.load_state_dict(weights, strict=True)
    return model.eval()


def run(root, key, device, folder):
    torch.manual_seed(0)
    torch.set_num_threads(4)
    if device == "auto":
        device = "mps" if torch.backends.mps.is_available() else "cpu"
    model = load(root, key).to(device)
    start = time.perf_counter()
    scores = {}
    for name in {
        "dover": ["technical", "aesthetic"],
        "fast": ["fragments"],
        "musiq": ["image"],
    }[key]:
        inputs = np.load(folder / (name + ".npy"), allow_pickle=False)
        values = []
        for image in inputs:
            x = torch.from_numpy(image).float().to(device)
            if name == "image":
                y = model(x.permute(2, 0, 1).unsqueeze(0) / 255)
            else:
                x = (x - x.new_tensor([123.675, 116.28, 103.53])) / x.new_tensor(
                    [58.395, 57.12, 57.375]
                )
                features = model[name + "_backbone"](x.permute(3, 0, 1, 2).unsqueeze(0))
                y = model["vqa_head" if key == "fast" else name + "_head"](features)
            values.append(y.mean().item())
        scores[name] = {"mean": float(np.mean(values)), "samples": values}
    return {
        "scores": scores,
        "device": device,
        "torch_version": str(torch.__version__),
        "inference_seconds": time.perf_counter() - start,
        "peak_rss_bytes": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
        * (1 if sys.platform == "darwin" else 1024),
    }


if __name__ == "__main__":
    root, key, device, folder = sys.argv[1:]
    with contextlib.redirect_stdout(sys.stderr), torch.no_grad():
        result = run(Path(root), key, device, Path(folder))
    print(json.dumps(result, allow_nan=False))
