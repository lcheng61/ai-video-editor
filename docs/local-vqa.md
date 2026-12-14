# Local DOVER, FAST-VQA and MUSIQ

This optional installation is intended for noncommercial evaluation. Review [DOVER's S-Lab terms](https://github.com/VQAssessment/DOVER/blob/f1ddc96215bc7fbcf8f315c65d47905f339c3419/LICENSE), [FAST-VQA's Apache file](https://github.com/VQAssessment/FAST-VQA-and-FasterVQA/blob/8db452e2caa5d5d4da507bcf577c19b8114f2ebd/LICENSE) and [additional S-Lab file](https://github.com/VQAssessment/FAST-VQA-and-FasterVQA/blob/8db452e2caa5d5d4da507bcf577c19b8114f2ebd/S-Lab-LICENSE), and [IQA-PyTorch's PolyForm terms](https://github.com/chaofengc/IQA-PyTorch/blob/main/LICENSE). No commercial use or redistribution permission for the checkpoints has been established. Keep upstream notices with their packages.

## Run

From the project root with the isolated environment installed, use

```bash
source .venv/bin/activate
python3 -m quality_engine benchmark --models dover fast musiq
python3 -m quality_engine validate "$HOME/workplace/videos2/DJI_20261113141601_0352_D.MP4" \
  --mode advanced_ai --models dover fast musiq --review --out reports/model-single
open reports/model-single/review.html
```

For a batch use a fresh folder. Add --resume to continue a previous run with the same settings.

```bash
python3 -m quality_engine batch "$HOME/workplace/videos2" --suffix _D \
  --mode advanced_ai --models dover fast musiq --out reports/model-batch
open reports/model-batch/batch_summary.html
```

Use a subset such as `--models musiq` to reduce work. Automatic PyTorch inference uses MPS when available and retries a failed worker on CPU. Use `--ai-device cpu` for CPU only. Worker timeout is 180 seconds per attempt. Models run sequentially. A timeout leaves that model unavailable. If services are blocked in a restricted environment, try local Terminal. Unavailable results remain cached for that batch. Use a new output folder to retry them.

## Interpret

Read candidate_models and, for paired videos, reference_models in ai_quality.json. Verify each status, device and checkpoint digest. The validator keeps its existing technical decision even when every optional model is unavailable. The model scores describe the display-converted video. To assess actual grades, supply rendered files to compare. The validate-lut command samples the source.

- DOVER returns separate raw technical and aesthetic means. It needs 192 or more constant-rate frames. It samples three 32-frame windows at stride two and one 32-frame view distributed across the clip.
- FAST-VQA-B uses four centered 32-frame windows at stride one, requiring at least 32 constant-rate frames. Short windows can overlap. All 197 technical tensors matched the DOVER technical branch after prefix mapping. The two sampling plans can produce different estimates. Avoid double weighting.
- The video models sample 49 fixed native 32 × 32 patches per window, up to 4K with both dimensions at least 224. The DOVER aesthetic view is area-resized to 224 × 224 before display conversion. Technical patches use the verified transform after extraction. Display model inputs are rounded to 8-bit RGB. Seeds, preprocessing and decoding can differ from published benchmarks.
- MUSIQ KonIQ-10k uses up to four existing display previews bounded by 480 × 480. Its learned image score can miss small native artifacts and temporal failures.

These are uncalibrated raw outputs on different scales. Do not average them or interpret them as percentages. The benchmark uses the same nine-second 320 × 240 moving pattern on CPU and automatic selection. Worker inference times exclude model loading. RSS figures exclude some GPU allocations and cannot measure total unified memory use.

## Reproduce the optional installation

The isolated environment and all weights live under `.cache/video-analysis/vqa` and are excluded from Git. Removing this cache removes the installation. Only run these steps on a new installation after approval. Commands assume the project Python 3.12 environment on Apple Silicon. No installer runs during validation.

```bash
set -e
V="$PWD/.cache/video-analysis/vqa"
test ! -e "$V"
.venv/bin/python3 -m venv "$V/env"
cd "$V"
env/bin/python -m pip install torch==2.15.0 torchvision==0.29.2 timm==1.0.32 einops==0.8.2 scipy==1.18.1 numpy==2.5.5 requests==2.34.2 pyyaml==6.0.4
env/bin/python -m pip check
env/bin/python -m pip download --no-deps --only-binary=:all: pyiqa==0.1.17
echo '4960281329ce82a099432a97d5c6d3734dd59279a9e5ae161712f8a6ea6ef50d  pyiqa-0.1.17-py3-none-any.whl' | shasum -a 256 -c -
unzip -q pyiqa-0.1.17-py3-none-any.whl -d iqa
git clone https://github.com/VQAssessment/DOVER.git DOVER
git -C DOVER checkout --detach f1ddc96215bc7fbcf8f315c65d47905f339c3419
git clone https://github.com/VQAssessment/FAST-VQA-and-FasterVQA.git fast
git -C fast checkout --detach 8db452e2caa5d5d4da507bcf577c19b8114f2ebd
curl -fLsS -o DOVER.pth https://github.com/QualityAssessment/DOVER/releases/download/v0.1.0/DOVER.pth
curl -fLsS -o fast-b.pth https://github.com/TimothyHTimothy/FAST-VQA/releases/download/v2.0.0/FAST_VQA_B_1_4.pth
curl -fLsS -o musiq.pth https://huggingface.co/chaofengc/IQA-PyTorch-Weights/resolve/main/musiq_koniq_ckpt-e95806b9.pth
cd -
```

The worker uses inference modules from the unpacked IQA-PyTorch wheel. No training package import is needed. Checkpoint SHA-256 values in quality_engine/perceptual.py pin the files observed in the tested installation. They provide a local integrity check, not publisher authentication. On mismatch, verify the source before using a replacement.
