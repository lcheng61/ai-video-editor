---
name: video-quality-validator
description: Independently audit a local video or compare it to a master or delivery specification. Use for decode integrity, timing, audio layout, bit depth, color statistics, possible spatial artifacts, temporal discontinuities, independent LUT style checks and suspected export changes.
---

# Video quality validator

From the repository root after ./setup.sh use Python, FFmpeg and FFprobe with the shared ai-video-editor, video-inspector, video-quality, technical-colorist and color_engine modules. No model is required. Inputs are local MOV, MP4, M4V or MKV files.

```sh
.venv/bin/python3 .agents/skills/video-quality-validator/scripts/run.py validate "$HOME/workplace/videos2/DJI_20261113141601_0352_D.MP4"
.venv/bin/python3 -m quality_engine validate-export /local/final.mp4 --reference /local/master.mov
```

Inspect quality_report.json, quality_report.md, frame_metrics.csv, issues.json and validation_decision.json in the printed output directory. For workflow and limitations see [validation policy](references/validation-policy.md) and [metrics](references/metrics.md). Report only compact numbers and decisions. No approval needed to read a selected video or write a fresh local report. Never modify footage or send frames or audio elsewhere. Do not approve a creative grade from this screen.

If sampling is unavailable, check recording metadata and the exact camera conversion. Use --profile rec709 only for independently confirmed display material. Treat decode failures separately from missing tools or unsupported inputs. Retry in a fresh folder. Run the synthetic regression test with `.venv/bin/python3 .agents/skills/video-quality-validator/scripts/test_validator.py`.

Professional adds native crop screening and original-cadence motion review. Inspect candidate.temporal.events, candidate.spatial and issues.json. Report sample measurements as uncertain cues. Confirm artistic grain, soft focus, scene lighting and intentional holds before suggesting corrective edits. Quick skips the artifact checks.

## Matched export scoring

Use only when the user or project explicitly confirms identical edit and grade decisions. Never infer this from filenames. Confirm each Rec.709 profile separately. Example for a known SDR delivery pair

```sh
.venv/bin/python3 -m quality_engine validate-export /local/final.mp4 \
  --reference /local/graded-master.mov --same-grade \
  --profile rec709 --candidate-profile rec709
```

Read encoding_quality.json for model, alignment, unavailable reasons, percentiles and intervals. Inspect encoding_frames.csv for scored frames. Missing or incompatible evidence leaves scores unavailable. Never treat Log-to-display changes or artistic intent as compression quality. See the [policy](references/validation-policy.md) for supported inputs.

## Compare the original and adaptive LUT

Use the original recording and the exact verified creative or combined look. Keep each ALCE grade.cube in its own directory with adaptation.json. Supply additional candidates using repeated --adaptive-lut arguments.

```sh
.venv/bin/python3 -m quality_engine validate-lut /local/source.MP4 \
  --original-lut "$HOME/LUTs/Original/teal-orange.cube" \
  --adaptive-lut /local/faithful/grade.cube \
  --adaptive-lut /local/balanced/grade.cube
```

Read artistic_preservation.json and quality_report.md. Distinguish isolated creative deviations, technical shifts and export interpolation error. An inconclusive or unavailable comparison cannot establish preservation. Do not claim subjective approval, skin detection, exact creator intent or technical improvement from these results.

## Independent adaptation checks

Run `.venv/bin/python3 -m color_engine.cli adaptive-lut clip.mp4 --look Original/teal-orange.cube --closed-loop --max-attempts 5 --budget-seconds 300` with a compatible installed look. This combines adaptive-lut and video-quality-validator. Read validation_decision.md and validation_decision.json before using grade.cube. A successful batch item can contain the original grade when improvement is uncertain. Validate any rendered export separately.

Test with `.venv/bin/python3 -m unittest discover -s tests -p validator_checks.py -k ClosedLoopChecks`.

## Project review

Run from the repository root with a fresh output path.

```sh
.venv/bin/python3 -m quality_engine batch "$HOME/workplace/videos2" --suffix _D --out reports/my-review
```

Add --resume with the same output path after interruption. Read batch_summary.json for review order and errors. Open batch_summary.html locally for the offline viewer. Use --recursive, --prefix, --suffix and repeated --extension filters as needed. Use --grades with a per-clip mapping as described in README.md. Add --review to single validation commands to create review.html.

Keep all stills, paths, playback and decisions local. Only the user records artistic preferences. Outliers and sampled scopes guide inspection. Browser playback can drift or lack codec support. Use a new report directory if cached results are damaged. Test with `.venv/bin/python3 -m unittest discover -s tests -p validator_checks.py -k ProjectReview`.

## Advanced AI (optional)

Run `.venv/bin/python3 -m quality_engine benchmark` to probe Vision on synthetic stills. For local inference use `.venv/bin/python3 -m quality_engine validate clip.mp4 --mode advanced_ai --review`. Batch and comparison commands also accept this mode. Requires macOS 15 or later with Swift and access to Vision. No model download or cloud API. Add --ai-device cpu for a CPU request.

Inspect ai_quality.json and review.html. Report only compact scores, model revision, compute policy and limitations. Aesthetics apply to the sampled source or rendered file. A virtual LUT candidate receives no aesthetic score. Never use preference scores to approve, reject, rank or tune a grade. If unavailable, keep professional results, inspect diagnostics and retry in a fresh output directory with local Vision access. No large installations without user approval.

Run `.venv/bin/python3 -m unittest discover -s tests -p validator_checks.py -k OptionalVision`.

## Optional noncommercial PyTorch models

With the isolated installation described in docs/local-vqa.md, run

```sh
.venv/bin/python3 -m quality_engine benchmark --models dover fast musiq
.venv/bin/python3 -m quality_engine validate clip.mp4 --mode advanced_ai --models dover fast musiq --review
```

For batch, supply a directory to batch with the same options. Never install weights during validation. Use only for approved noncommercial evaluation. Confirm each requested model status under candidate_models in ai_quality.json. DOVER technical and FAST-VQA share learned parameters. Disclose missing inputs, device retries and sample limitations. Keep outputs advisory. Run `.venv/bin/python3 -m unittest discover -s tests -p validator_checks.py -k ExternalModels`.

## Blinded preference study

Use the sibling adaptive-lut study command with disjoint calibration and evaluation sources. For example

```bash
.venv/bin/python3 -m color_engine.study prepare --calibration ~/workplace/videos --evaluation ~/workplace/videos2 --look Original/teal-orange.cube --out reports/study
```

Open calibration.html locally. Only the reviewer chooses options. See README.md for freezing votes and scoring evaluation. Keep study.json, metrics.json and the mode mapping hidden from the reviewer until voting ends. Never represent missing votes as agreement. Test with `.venv/bin/python3 -m unittest discover -s tests -p validator_checks.py -k BlindStudy`.

## Paired cinematic assessment

For an explicitly confirmed same edit use the [cinematic workflow](../../../docs/cinematic-models.md). Example for two verified Rec.709 inputs

```sh
.venv/bin/python3 -m quality_engine.cinematic original.mov graded.mov --same-edit --profile rec709 --candidate-profile rec709 --out reports/motion-01
```

Read cinematic.json for decoded windows and temporal evidence. Optional local judges require separate checkpoints. Missing evidence stays unavailable. Never use model preference to grant approval. Run `PYTHONPATH=. .venv/bin/python3 tests/validator_checks.py CinematicTests` for the synthetic checks.

## Install optional cinematic judges

From the repository root on Apple Silicon after setup, use the dedicated installer. Run the command for the requested model only. Get explicit approval before downloading weights or large dependencies. Qwen needs about 3.1 GB of model files and VADB about 773 MB, plus Python environments. The plan without flags does not download anything.

```sh
.venv/bin/python3 -m quality_engine.install_judge qwen --install
.venv/bin/python3 -m quality_engine.install_judge vadb --install
```

Each command verifies pinned SHA-256 hashes and runs a local identity comparison. Replace --install with --check for offline verification. Reuse matching local weights. On checksum errors preserve the existing folder and report the conflicting file. Do not fetch a dataset. Installation is separate from routine validation. Use --models vadb qwen with the paired cinematic command once installed. See [setup and limitations](../../../docs/cinematic-models.md#optional-models).

## Phase 14 and 15 checks

Use the [evaluation guide](../../../docs/evaluator-comparison.md) for paired local cinematic reports and optional independent human labels. Keep each recording session together. Never manufacture votes or use fusion to approve a grade.

```sh
.venv/bin/python3 -m quality_engine.tournament reports/pairs.json --out reports/comparison-01.json
.venv/bin/python3 -m quality_engine.regression --out reports/controls-01.json
```

The second command runs six local controls. Add closed-loop output directories before --out to check their recorded evidence and LUT hashes. A failed audit exits nonzero. A passing run grants no export permission. Both commands use the existing project environment, write fresh JSON and require no model downloads.
