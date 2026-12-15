"""Optional CPU adapter contract test with a generated CLIP-shaped checkpoint."""

import sys
from pathlib import Path
from tempfile import TemporaryDirectory

import numpy as np
import timm
import torch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from quality_engine.judge_worker import vadb


def synthetic(root):
    torch.manual_seed(101)
    torch.set_num_threads(2)
    # Convert an untrained timm state back to the expected upstream CLIP keys.
    source = timm.create_model(
        "vit_base_patch32_clip_quickgelu_224", pretrained=False, num_classes=512
    )
    visual = {}
    for name, v in source.state_dict().items():
        if name == "head.bias":
            continue
        if name == "head.weight":
            name, v = "proj", v.T
        elif name == "cls_token":
            name, v = "class_embedding", v.squeeze()
        elif name == "pos_embed":
            name, v = "positional_embedding", v.squeeze(0)
        else:
            for first, second in [
                ("patch_embed.proj", "conv1"),
                ("blocks.", "transformer.resblocks."),
                ("norm_pre.", "ln_pre."),
                ("norm1.", "ln_1."),
                ("norm2.", "ln_2."),
                ("norm.", "ln_post."),
                ("attn.qkv.", "attn.in_proj_"),
                ("attn.proj.", "attn.out_proj."),
                ("mlp.fc1", "mlp.c_fc"),
                ("mlp.fc2", "mlp.c_proj"),
            ]:
                name = name.replace(first, second)
        visual["clip.visual." + name] = v
    torch.save(visual, root / "encoder.pt")

    def head(names):
        weights = {}
        for name, x, y in zip(names, [512, 512, 256], [512, 256, 1]):
            weights[name + ".weight"] = torch.randn(y, x) * 0.03
            weights[name + ".bias"] = torch.zeros(y)
        return weights

    torch.save(
        head(["feature_extractor.0", "feature_extractor.2", "regression_head"]),
        root / "overall.pth",
    )
    general = {}
    for i in range(6):
        general.update(head([f"branches.{i}.Mlp.{k}" for k in (0, 2, 4)]))
    torch.save(general, root / "general.pth")


if __name__ == "__main__":
    with TemporaryDirectory() as tmp:
        synthetic(Path(tmp))
        pair = np.full((2, 12, 90, 160, 3), 0.5, dtype=np.float32)
        report = vadb(pair, Path(tmp))
        if (
            len(report["original"]) != 7
            or report["original"] != report["candidate"]
            or not np.isfinite(list(report["original"].values())).all()
        ):
            raise AssertionError("Expected identical finite responses for both inputs")
        print("Synthetic CLIP and seven scoring heads passed. No trained weights used.")
