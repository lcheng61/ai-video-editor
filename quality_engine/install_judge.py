"""Explicit optional model installation. Validation never calls this module."""

import argparse
import json
import os
import platform
import subprocess
import sys
from pathlib import Path
from tempfile import TemporaryDirectory

from color_engine.core import sha

ROOT = Path(__file__).resolve().parents[1]
CACHE = ROOT / ".cache/video-analysis/vqa"
QWEN = "Qwen3-VL-4B-Instruct-4bit"
HF = f"https://huggingface.co/mlx-community/{QWEN}/resolve/2fd8dacbdb8f1e54b8c005f081ec5bf79c56376b"
GIT = "https://raw.githubusercontent.com/BestiVictory/VADB/8f8143bc47a8ede070d5210a8c1772c482741d96"
VADB = {
    "encoder.pt": (
        "https://drive.usercontent.google.com/download?id=1NdZxJVEIAOTZX6S-iTqIlbwln-DjLpTo&export=download&confirm=t",
        "91e8eab6ec8ae377f0e93db404fe3806329b0f2bb07017ba36ec541d81143e0a",
    ),
    "overall.pth": (
        GIT
        + "/1TotalScore/AestheticPredictor_epoch15_train_loss0.2937_test_loss0.2935_best.pth",
        "5fb53a7bec8aea52417d8361b9f81d6d65568d8779f801d6629ac06f7238a4e1",
    ),
    "general.pth": (
        GIT
        + "/2GeneralAttribute/IntegratedAestheticPredictor_epoch5_avg_test_loss_0.3734_best.pth",
        "9395d1b0ebf9e4ea0472ea307ca7d55869c9975e06385cd99af5236adbe85838",
    ),
}
PACKAGES = {
    "qwen": ["mlx-vlm==0.8.4", "mlx==0.32.5"],
    "vadb": ["torch==2.15.0", "torchvision==0.29.2", "timm==1.0.32"],
}


def manifest(name):
    if name == "vadb":
        return VADB
    hashes = json.loads(Path(__file__).with_name("qwen4b.json").read_text())
    return {k: (f"{HF}/{k}", v) for k, v in hashes.items() if k != "README.md"}


def verify(folder, items):
    for key, (_, expected) in items.items():
        path = folder / key
        if not path.is_file() or sha(path) != expected:
            raise ValueError(
                f"Missing or mismatched {path}. Existing files left intact."
            )


def weights(folder, items):
    if os.path.lexists(folder):
        verify(folder, items)
        return
    folder.parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=folder.parent) as tmp:
        stage = Path(tmp)
        for key, (url, _) in items.items():
            print("Downloading", key, flush=True)
            subprocess.run(
                [
                    "curl",
                    "-q",
                    "--proto",
                    "=https",
                    "--retry",
                    "3",
                    "-fSL",
                    url,
                    "-o",
                    stage / key,
                ],
                check=True,
            )
        verify(stage, items)
        if os.path.lexists(folder):
            raise FileExistsError(folder)
        stage.rename(folder)


def runtime(name, env):
    python = env / "bin/python3"
    if not os.path.lexists(env):
        subprocess.run([sys.executable, "-m", "venv", env], check=True)
        (env / ".judge-installing").touch()
    marker = env / ".judge-installing"
    if marker.exists() and not env.is_symlink():
        subprocess.run([python, "-m", "pip", "install", *PACKAGES[name]], check=True)
        marker.unlink()


def check(name, root):
    import numpy as np

    from .judges import judge

    args = argparse.Namespace(
        model_root=root,
        models=[name],
        intent="Identify identical images. Return a tie when equal.",
    )
    x = np.zeros((2, 12, 90, 160, 3), dtype=np.float32)
    x[:, :, :, :, 0] = np.linspace(0, 1, 160)
    x[:, :, :, ::8, 1] = 1
    result = judge(args, x)[name]
    if result["status"] != "measured":
        raise ValueError(result["reason"])
    if name == "vadb" and any(abs(v) > 1e-5 for v in result["delta"].values()):
        raise ValueError("VADB identity check failed")
    print(
        json.dumps(
            {
                k: result[k]
                for k in (
                    "versions",
                    "seconds",
                    "peak_rss_bytes",
                    "choice",
                    "order_consistent",
                    "delta",
                )
                if k in result
            }
        )
    )


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("model", choices=PACKAGES)
    action = p.add_mutually_exclusive_group()
    action.add_argument(
        "--install",
        action="store_true",
        help="Download missing weights and install isolated dependencies",
    )
    action.add_argument(
        "--check", action="store_true", help="Offline checksum and synthetic inference"
    )
    args = p.parse_args()
    name = args.model
    link = CACHE / name
    folder = (
        Path.home() / "Models" / QWEN
        if name == "qwen" and not os.path.lexists(link)
        else link
    )
    env = CACHE / ("qwen-env" if name == "qwen" else "env")
    print(f"{name} weights {folder.resolve()} | runtime {env.resolve()}", flush=True)
    if not args.install and not args.check:
        print(
            "Plan only. Use --install for setup or --check for offline testing.",
            PACKAGES[name],
        )
        return
    try:
        if args.install:
            if platform.system() != "Darwin" or platform.machine() != "arm64":
                raise ValueError("This installer targets Apple Silicon macOS")
            CACHE.mkdir(parents=True, exist_ok=True)
            weights(folder, manifest(name))
            if link != folder:
                link.symlink_to(folder, target_is_directory=True)
            runtime(name, env)
        else:
            verify(link, manifest(name))
        check(name, CACHE)
    except (OSError, ValueError, subprocess.CalledProcessError) as e:
        p.error(str(e))


if __name__ == "__main__":
    main()
