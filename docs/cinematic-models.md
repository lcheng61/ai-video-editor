# Cinematic comparison and local judges

Phase 11 compares matched edits at original cadence. Phases 12 and 13 add optional, isolated workers. Both trained judges passed synthetic smoke tests on Apple Silicon. The existing grading and approval policies do not consume their opinions.

## Compare two local files

Run from the repository root with an unused output directory. Use the two profile overrides below only for confirmed Rec.709 material. Omit either override to detect that input and resolve its verified camera transform from the library.

```sh
source .venv/bin/activate
python3 -m quality_engine.cinematic original.mov candidate.mov \
  --same-edit --profile rec709 --candidate-profile rec709 \
  --frames 24 --out reports/motion-01
```

The caller confirms the shots, frame order and editing decisions match. The grades may differ. Equal timing alone cannot prove matching content. Use upright square pixels, matching resolution and decoded frame counts. The runner rejects known HDR transfers, unsupported primaries, missing or non-increasing timestamps, cadence gaps and mismatched relative timelines. It records source hashes and conversion IDs. Study previews alone cannot provide motion evidence.

The engine streams the entire pair with a software decoder and samples three non-overlapping windows at the beginning, middle and end. Choose 12–120 frames per window, with at least three times that many decoded frames. Times are FFprobe best-effort presentation timestamps in seconds relative to each stream start, rounded to microseconds. A decoded ordinal distinguishes repeated visual content. This partition is internal to the comparison. It cannot establish that a prior optimizer excluded the same timestamps.

Open cinematic.json in the output directory.

- **temporal** contains per-input events including intervals, confidence, measurements, severity, actions, cuts and coverage limits. The full-cadence screen uses 160×90. Use the regular validator for native-resolution artifact checks.
- **windows** records ordinals and times plus mean frame statistics in display RGB, using a 320-pixel long edge. The luminance statistics are code-value proxies. Hue bins are 30 degrees wide starting at red, weighted by HSV saturation times value. The edge centroid is normalized by image extent. Motion is the median reliable phase-correlation displacement as a fraction of the frame diagonal per pair. Neither identifies the subject. Missing depth or mood is null. Crossing a detected cut invalidates that window for both inputs.
- **models** records optional outputs on the final window only. Each worker uses the same synchronized converted frames clipped to unit display range. Indices are relative to the final window. A missing worker or file, malformed answer, cut or timeout leaves the relevant assessment unavailable. The command may succeed with unavailable judges. Check each status before comparing results.

## Optional models

After repository setup, use the optional installer on Apple Silicon (tested with Python 3.12). Run just the command for the model you need.

```sh
.venv/bin/python3 -m quality_engine.install_judge vadb --install
.venv/bin/python3 -m quality_engine.install_judge qwen --install
```

Omit the flag to preview paths and package pins. Use `--check` for checksum verification and offline inference on synthetic identical inputs. Only `--install` can download weights and Python packages. VADB uses about 773 MB for its three files. Qwen uses about 3.1 GB under `~/Models/Qwen3-VL-4B-Instruct-4bit` and a local symlink. The installer reuses compatible files and existing environments. Missing environments are created under the default model root. Keep the Phase 7 env if already installed. If a runtime is missing dependencies, inspect the reported environment before changing it.

The installer checks SHA-256 values before publishing a downloaded directory. A changed or incomplete existing checkpoint produces an error. Preserve it and use a clean location or restore the reported file from the pinned release. The Google Drive encoder may be rate limited. Retry later if the response fails verification. The [Qwen release](https://huggingface.co/mlx-community/Qwen3-VL-4B-Instruct-4bit/tree/2fd8dacbdb8f1e54b8c005f081ec5bf79c56376b) is pinned to the tested 4B version. Other models require separate provisioning.

Use locally provisioned and trusted files. No model weights or source videos are bundled. Neither worker installs anything. Use `--model-root` to change the default directory shown below.

```text
.cache/video-analysis/vqa/
  env/bin/python3
  vadb/encoder.pt
  vadb/overall.pth
  vadb/general.pth
  qwen-env/bin/python3
  qwen/config.json
  qwen/… complete local MLX checkpoint and processor files
```

```sh
python3 -m quality_engine.cinematic original.mov candidate.mov \
  --same-edit --profile rec709 --candidate-profile rec709 \
  --models vadb qwen --intent "Retain sunset warmth and shadow silhouettes" \
  --out reports/judges-01
```

The workers run sequentially with a 300-second limit each. Hugging Face and Transformers offline flags are set. Inputs use a temporary local array, removed on exit. Use verified local environments. Offline flags are not an OS network sandbox. Successful workers report versions, checkpoint hashes, runtime and process peak RSS. RSS does not capture all GPU allocations.

### VADB-Net

Adapted for CPU from [Qiao et al., VADB](https://github.com/BestiVictory/VADB/tree/8f8143bc47a8ede070d5210a8c1772c482741d96), code and models under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). The separate noncommercial dataset is unused. The upstream README links the pretrained video encoder. The matching overall head is in 1TotalScore and the six-branch head in 2GeneralAttribute. Do not substitute a stock CLIP encoder. Use the Phase 7 isolated environment with PyTorch, torchvision and timm. The CPU port loads tensor-only weights, converts compatible CLIP visual keys with timm, checks the architecture strictly and averages twelve visual embeddings. It uses uniformly spaced frames inside the final window and a 224-pixel center crop. Sampling differs from the upstream dataset pipeline. The seven raw outputs cover overall aesthetics, composition, shot size, lighting, tone, color and depth of field. No calibration, human-specific heads or universal scoring scale is implied.

### Qwen3-VL

The tested local checkpoint is Qwen3-VL-4B-Instruct-4bit. The larger untested target is the [MLX community 4-bit 8B Instruct conversion](https://huggingface.co/mlx-community/Qwen3-VL-8B-Instruct-4bit) of [Qwen3-VL](https://huggingface.co/Qwen/Qwen3-VL-8B-Instruct), listed under Apache 2.0. Use a separate Apple Silicon environment with mlx-vlm and Pillow. Only local model directories are supplied to MLX. Each input is a contact sheet with three ordered frames. This is a still-image comparison. It cannot judge motion. The fixed rubric embeds the declared intent, rejects instructions in depicted text and requests a strict choice plus explanation. Treat explanations as untrusted text. Two runs reverse presentation order, with temperature zero and at most 160 generated tokens each. Inconsistent choices or a decisive preference on identical inputs lead to abstention. A schema failure makes the judge unavailable. A prompt digest identifies the exact intent and rubric.

To reuse a local 4B MLX model with mlx-vlm installed in the project virtual environment, run these once from the repository root with both link names unused.

```sh
mkdir -p .cache/video-analysis/vqa
ln -s "$HOME/Models/Qwen3-VL-4B-Instruct-4bit" .cache/video-analysis/vqa/qwen
ln -s "$PWD/.venv" .cache/video-analysis/vqa/qwen-env
```

Use `--models qwen` for Qwen alone. The links are local and ignored by Git. The trained smoke test in [TEST_REPORT.md](../TEST_REPORT.md#qwen-4b-offline-smoke-test) is separate from the mocked tests.

## Verification

```sh
PYTHONPATH=. .venv/bin/python3 tests/validator_checks.py CinematicTests
.cache/video-analysis/vqa/env/bin/python3 tests/cinematic_worker_checks.py
```

The optional second test creates an untrained CLIP-shaped state and generated scoring heads in a temporary directory. It checks tensor conversion and equality on identical inputs. The main suite mocks MLX generation to check ordering, format and fallback. Neither test measures trained-model accuracy. Before using learned outputs, verify checkpoint provenance and compatibility, compare with upstream scores on the same material, measure repeated latency and memory, and test swapped pairs on disjoint clips.
