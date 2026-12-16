# Video quality validator test report

## Phase 0 audit

On the local arm64 Mac, the baseline ./verify.sh passed. Python 3.12.16, FFmpeg and FFprobe 9.1, OpenCV 5.1.0.95, NumPy 2.5.5, SciPy 1.18.1, Colour Science 0.4.7, OCIO 2.6.0, PySceneDetect 0.7.4 and Matplotlib 3.11.2 were present. No dependency changes. The [tool and license review](.agents/skills/video-quality-validator/references/metrics.md) covers deferred models.

FFmpeg listed blackdetect, blockdetect, blurdetect, freezedetect, signalstats, scdet, psnr, ssim and libvmaf. This temporary synthetic probe returned libvmaf 3.2.0 with vmaf, float_ms_ssim and cambi keys for mirrored 320×180 input. The four-frame log reported 165.44 fps. That tiny test establishes availability only.

```sh
work=$(mktemp -d)
ffmpeg -v error -f lavfi -i testsrc2=size=320x180:rate=4:duration=1 \
  -filter_complex "split[a][b];[a][b]libvmaf=feature=name=cambi|name=float_ms_ssim:log_fmt=json:log_path=$work/v.json" -f null -
```

## Phase 1 checks

```sh
.venv/bin/python3 .agents/skills/video-quality-validator/scripts/test_validator.py
./verify.sh
```

All 12 validator tests passed in 4.304 s standalone and 4.337 s within the passing full suite. The initial corrupt-file case exposed a missing timing field when probing failed. The repaired path emits REJECT and preserves a diagnostic. Tests cover declared and decoded counts, 10-bit and 8-bit, audio loss, geometry, frame rate, duration, cadence gaps, checksum success and failure, intentional edits, corrupt input, missing reference, unknown profile, a static dark control, ramps, clipping, cast, chroma, range and paired black/white CIEDE2000. No subjective preference or model tests were run.

## Local smoke benchmark

DJI clip 0352, 3840 × 2160, 10-bit 4:2:0 D-Log, 30000/1001 fps, 41.4414 s. The existing verified technical conversion was used. Run from the repository root with an unused output directory.

```sh
for mode in quick professional; do
  .venv/bin/python3 -m quality_engine validate "$HOME/workplace/videos2/DJI_20261113141601_0352_D.MP4" --mode "$mode"
done
```

| Mode | Samples | Analysis seconds | Python RSS bytes | Largest child RSS bytes | Local example report |
|---|---:|---:|---:|---:|---|
| Quick | 4 | 2.088 | 142721024 | 705331200 | reports/vqve-p1-quick/quality_report.json |
| Professional | 12 | 77.395 | 142753792 | 729300992 | reports/vqve-p1-professional/quality_report.json |

One run each, using process high-water marks separately, excluding interpreter startup and report serialization. No aggregate peak inferred. Quick returned HUMAN_REVIEW_REQUIRED because full decoding was skipped. Professional returned ACCEPT for the measured scope, 1,242 decoded video frames, constant cadence, 1,942 audio frames, zero start difference and audio ending 12.067 ms earlier. No sampled thresholds triggered. Local reports remain ignored. The single clip is a smoke test. No artistic validation, AI inference, production quality calibration or speed guarantee follows. Next test native spatial and scene-aware temporal detection against paired defect and intentional-look controls.

## Phase 2 native artifact and temporal screening

The same standalone validator test command now runs 21 tests. All passed in 6.459 seconds. The full ./verify.sh suite also passed with all 21 validator tests in 9.778 seconds. No new packages or weights were installed. The synthetic suite checks luma and isoluminant banding, blocking, edge rebounds, softness, grain, aligned motion, detail loss, repetition, freezes, blackouts, lighting and color changes, noise and shot resets. Controls include a smooth ramp, clean edges, soft focus, constant dark footage, warm and tinted scenes, fades, pans and a hard cut. The synthetic encoded blackout was located at 0.7–1.0 s. All 23 frames in the variable timing case were processed.

An initial structural test missed a cut between two scenes with similar tile means. The revised test compares aligned structure as well. Initial halo estimates responded to fine grain. The revised metric requires flat shoulders on isolated edges. This reduces coverage and leaves the result unavailable when evidence is insufficient.

Run the following from the project root to reproduce the professional smoke benchmark with a new output directory.

```sh
.venv/bin/python3 -m quality_engine validate "$HOME/workplace/videos2/DJI_20261113141601_0352_D.MP4" --mode professional
```

The local example is reports/vqve-phase2-final/quality_report.json. The final run took 101.656 s for 41.4414 s of 4K 10-bit D-Log. Python peak RSS was 133808128 bytes and largest child peak RSS was 746651648 bytes. A verification run overlapped part of this benchmark. The temporal scan requested VideoToolbox and consumed 1,242 frames. Native inspection sampled 36 regions at 12 times. The technical decision was ACCEPT with no review intervals or hard failures. Halo evidence was unavailable across these regions. The earlier prototype reported two weak halo cues before the grain control was added. Neither result establishes the true presence or absence of halos. No subjective inspection or reference alignment was performed. Next verify aligned same-grade pairs and native CAMBI against controlled gradients.

## Phase 3 matched export metrics

Run `.venv/bin/python3 tests/benchmark_encoding.py` to create temporary synthetic media, validate seven pairs and write local reports. The example run is reports/encoding-benchmark-20261213-221353-873766/benchmark.json. The local FFmpeg 9.1 build used libvmaf 3.2.0 with vmaf_v0.6.1 for SD and ramps and vmaf_4k_v0.6.1 for UHD. No weights or dependencies were added.

| Native synthetic pair | Seconds | PSNR dB | SSIM | MS-SSIM | VMAF | CAMBI |
|---|---:|---:|---:|---:|---:|---:|
| 640×360, CRF 20 | 1.623 | 47.85 | .99764 | .99947 | 98.71 | .197 |
| 640×360, CRF 42 | 1.596 | 32.38 | .95072 | .97795 | 66.67 | 1.218 |
| UHD 10-bit, CRF 32 | 5.310 | 47.36 | .99744 | .99940 | 97.78 | .903 |
| Ramp, identical | .911 | infinity | 1 | 1 | 97.40 | .435 |
| Ramp, step 4 | .920 | 56.52 | .99914 | .99966 | 100 | 10.660 |
| Ramp, step 8 | .878 | 49.54 | .99664 | .99770 | 100 | 0 |
| Ramp, step 16 | .882 | 43.09 | .99162 | .98933 | 100 | 0 |

The 48-frame SD pair used a CRF 10 master. The eight-frame 3840×2160 test used a CRF 12 master and peaked at 124567552 bytes Python RSS and 2412183552 bytes for the largest child. The four-frame FFV1 ramps used 1280×720 10-bit luma gradients at constant chroma. CAMBI flagged step 4 but missed the larger steps. VMAF was also insensitive to these synthetic steps. Preserve independent staircase screening and inspect suspect gradients. This small synthetic benchmark does not establish performance on real productions or calibrated thresholds. No matched real graded master and export were supplied.

The regression suite checks mismatched tags and profiles, HDR, format and count conflicts, missing confirmation, a shifted edit, an altered grade, simulated libvmaf failure, exact identity, compression ordering and retention of late severe intervals. The early local fixture had missing transfer and primaries tags and was correctly withheld. Regenerating explicitly tagged synthetic material enabled scoring.

All 28 validator tests passed in 11.868 seconds during the passing ./verify.sh run. Next validate artistic signatures against independent probes and separate technical baselines.

## Phase 4 independent style checks

The standalone validator test command now covers 37 cases. All 37 passed in 21.349 seconds within the passing ./verify.sh run. The nine new checks cover a real generator round trip on synthetic video, independent candidate handling, changed hashes, conflicting replay parameters, technical-only adjustments, modified neutral tint and black level, a localized hue shift, skin patches, monochrome hue suppression, gamut precision, missing baselines, inaccessible chart patches and combined conversion ordering. No new dependencies.

Local DJI 0352, 4K 10-bit D-Log, 41.4414 seconds. Three 65-point Teal and Orange candidates generated by ALCE from the same original look all passed its optimizer. The professional validator independently checked every stored node with maximum residual below 0.000000005. It used the same 12 requested times outside every candidate's training and validation sets. The measured run took 111.736 seconds. Peak Python RSS was 315998208 bytes. Largest child RSS was 728072192 bytes.

| Mode | Style result | Max excursion in 10-bit units | Fraction exceeding one code of added excursion | Bake ΔE00 P95 |
|---|---|---:|---:|---:|
| Faithful | Preserved | 0.323 | 0% | 0.0382 |
| Balanced | Preserved | 0.925 | 0% | 0.0371 |
| Adaptive | Deviated | 1.276 | 1.149% | 0.0351 |

The provisional trigger is above 1% of probes. The first implementation counted every boundary crossing, treating sub-code changes like large ones. After inspecting the initial results we retained raw excursion evidence and applied a one-code tolerance. These are development findings, not blind calibration. The adaptive result warrants review. No sampled video pixel exceeded the display range for any variant. No subjective inspection was performed. See reports/vqve-p4-teal-professional/quality_report.md locally.

Earlier Natural grades also passed the style checks on 0352, 0354 and 0356 in Quick mode, respectively 4.845, 4.223 and 4.461 seconds. Each used four additional times and the legacy filename-only source check. Grade 0354 had zero applied offsets. The reports are in reports/vqve-style-natural-* locally. The README shows the reproducible command sequence. Future work needs independent technical improvement tests and bounded feedback before automatic acceptance.

## Phase 5 independent selection

`./verify.sh` passed including 45 validator tests in 19.767 seconds for the validator suite. Run `.venv/bin/python3 -m unittest discover -s tests -p validator_checks.py -k ClosedLoopChecks` for focused coverage of bounded retries, sample isolation, protected lighting, fallback and final rejection. A synthetic gray Rec.709 clip passed selection and final validation with the natural look.

Local DJI 0352, 4K D-Log, cached profile, adaptive Teal and Orange, 65³. The loop took 79.17 seconds. Peak RSS was 333,201,408 bytes for Python and 729,104,384 for the largest child, measured separately. Attempt one exceeded gamut limits. Attempts two through four shifted protected lighting. Attempt five improved 50% of selection frames with mean gain 0.00015. No finalist qualified. HUMAN_REVIEW_REQUIRED retained a byte-identical match to a separate original-mode bake verified with cmp. Local example in `reports/vqve-p5-0352/validation_decision.md`. One clip cannot establish human preference or calibrate thresholds.

## Phase 6 project review

`./verify.sh` passed. All 48 validator tests ran in 25.250 seconds. Focused checks with `.venv/bin/python3 -m unittest discover -s tests -p validator_checks.py -k ProjectReview -k generated_grade_round_trip` passed all four cases covering ranking, corruption isolation, filtering, escape handling, checksum and settings invalidation, scopes, native dimensions, paired videos and per-clip LUT recipes with a missing candidate. Headless Chrome loaded two players and the approval control for synthetic paired video. Interactive timing, HEVC support and browser storage persistence remain browser-dependent. No manual votes were entered.

A local Quick batch of DJI 0352, 0354 and 0356 took 14.348 s and reused all three results in 0.326 s on resume. All three required review with zero critical findings. Recorded high-water marks through validation reached 164,249,600 bytes in Python and 866,549,760 bytes for the largest child. These separate readings precede the last preview generation. All three native stills were present. Local example at reports/project-review/batch_summary.html. A separate DJI 0352 validate-lut check produced original and candidate panels. This small run cannot calibrate artistic preference or group outlier detection.

## Phase 7 optional Vision

`./verify.sh` passed including 51 validator tests in 28.867 seconds. The focused command `.venv/bin/python3 -m unittest discover -s tests -p validator_checks.py -k OptionalVision` passed three tests for missing dependencies, CPU fallback, timeouts, malformed responses, cleanup, bounded samples and an unchanged rejection despite a maximum model score.

On the arm64 Mac running macOS 27.2.1, Vision failed inside the execution sandbox. Normal local access enabled both compute policies. The first `python3 -m quality_engine benchmark` run on three synthetic 320 × 180 inputs measured 0.402 s CPU inference and 0.065 s automatic inference. CPU ran first and took 25.976 s including initial Swift setup. Automatic scheduling took 0.067 s total after compilation. No device-specific acceleration claim follows from this single ordered run. Raw medians differed (−0.7874 and −0.7902). See reports/phase7-probe/benchmark.json. A second run in reports/phase7-resource-probe/benchmark.json measured Python peak RSS 94,715,904 bytes and largest child 168,902,656 bytes including compiler activity.

DJI 0352 in advanced_ai mode completed technical analysis in 91.341 s before viewer generation. The technical screen passed with zero issues. Vision revision 1 evaluated 12 technical display samples from D-Log. Automatic scheduling took 0.145 s for inference and 0.628 s including staging and helper setup. Median 0.4486. Recorded Python peak RSS 150,126,592 bytes and largest child 789,544,960 bytes. See reports/phase7-0352/review.html and ai_quality.json. No human preference calibration, MPS benchmark or external model measurements were made.

## Phase 7 external model follow-up

The isolated Python 3.12 installation passed pip check. All three checkpoints loaded with strict key matching. Comparing the DOVER technical and FAST-VQA-B weights after mapping prefixes found 197 identical tensors out of 197. The first synthetic integration exposed FFmpeg expression depth failures at 170 frame indices. A balanced sum and a 216-frame regression fixture now cover all perspectives. The previous missing-model test now explicitly simulates absent adapters so it also works on a provisioned Mac.

The command `.venv/bin/python3 -m quality_engine benchmark --models dover fast musiq --out reports/three-machine` ran CPU then automatic MPS inference on the same 320 × 240 synthetic pattern. Worker inference seconds and process peak RSS below exclude the parent process. GPU allocations can be absent from RSS. Timing includes other concurrent checks, so these are single-run observations.

| Model | CPU seconds | MPS seconds | CPU RSS bytes | MPS RSS bytes |
|---|---:|---:|---:|---:|
| DOVER | 4.845 | 3.638 | 6,658,113,536 | 924,073,984 |
| FAST-VQA-B | 6.121 | 3.889 | 4,683,661,312 | 800,702,464 |
| MUSIQ | 1.272 | 1.100 | 688,177,152 | 705,822,720 |

Absolute differences between CPU and MPS means were below 0.00003 on this fixture. Local DJI 0352 D-Log validation took 119.998 seconds before viewer creation. Zero technical issues. MPS inference seconds were 4.783, 1.882 and 0.189 respectively. Raw DOVER technical −0.10562 and aesthetic 0.07177, FAST-VQA −0.09535 and MUSIQ 60.98195. Repeated DJI runs agreed to five decimals. See reports/three-dji-verified/ai_quality.json and review.html. These results demonstrate functioning inference, without human calibration or evidence that a grade improved.

The default macOS 27.2 SDK failed compiling the existing technical-colorist Compare.swift due to a missing SwiftUIMacros.StateMacro plugin, including outside the sandbox. Running `SDKROOT=/Library/Developer/CommandLineTools/SDKs/MacOSX26.5.sdk ./verify.sh` passed all local checks including 55 validator tests in 28.536 s. The system SDK was unchanged.

## Phase 8 pilot

Ran color_engine.study prepare on eight original DJI clips from two recording sessions with the local Original/teal-orange.cube creative look. Excluded five trimmed copies. The first exploratory run generated per-clip assets before the report writer was in place. A fresh complete run in reports/phase8-review succeeded with balanced sampling, six held-out times per clip, five variants and 65³ grids. The five calibration files were Rec.709 and the three evaluation files were D-Log. Capture profile is confounded with group. No scene coverage or generalization claim is supported. The requested approximately 20 originals and separate human judgments remain outstanding.

The sum of clip processing times was 77.145 seconds with warmed profile caches. Python peak RSS reached 286,212,096 bytes. This excludes child process memory and initial discovery. The 40 clip-mode cases produced 32 distinct preview sets and 96 PNGs. See study.json and the individual metrics.json files after blind voting. Agreement is pending real votes. No expert consensus or human labels were fabricated.

Three BlindStudy checks passed including duplicate content rejection, wrong-stage votes, freezing, final write protection, disjoint timestamps, resume and a synthetic two-clip end-to-end run. SDKROOT=/Library/Developer/CommandLineTools/SDKs/MacOSX26.5.sdk ./verify.sh passed, including 58 validator tests in 32.950 seconds.

## Phases 9 and 10

Local run with the existing virtual environment

```sh
.venv/bin/python3 -m quality_engine.benchmark --study reports/phase8-review --out reports/phase9-10-pilot
.venv/bin/python3 -m quality_engine.benchmark --out reports/phase10-synthetic
PYTHONPATH=. .venv/bin/python3 tests/validator_checks.py MachineBenchmark BlindStudy
```

The local study directory is excluded from Git. New checkouts can run the synthetic command and tests, which prepare their own controls. Fresh combined runs produced byte-identical pairs.csv, benchmark.md and challenges.json. Resuming recovered the same metrics. The synthetic-only result matched the combined challenge data. Combined execution recorded 1.283 seconds and 174,931,968 bytes of peak process RSS. This excludes original decoding, grading and model inference.

| Test | Result |
|---|---|
| Saved DJI study | Original retained 8/8. Of 24 attempted adaptations, 22 requested review, 2 rejected, 23 preserved style. Eight shared the original preview. There were 55 distinct within-shot preview pairs across 80 mode pairs. |
| Supplied inverse | 5/9 selected, 4 abstentions, 0 wrong directions and 0 order reversals. Always retaining the input would solve 0/9. |
| Balanced optimizer | Reduced mean absolute RGB error in 7/9 cases, obtained independent technical approval in 5/9. |
| Defect cues | 24/33 matched, eight missed, one unavailable. Ten intentional temporal controls produced zero alarms. |

The selector abstained for the smallest bright offset and every tint offset. The existing gain rule rewards exposure or recovered tonal detail. Neutral tint recovery alone earns no direct credit. Both stronger inverse tints exceeded the chroma-change limit. No grading thresholds were changed. All three blur trials missed the target, including one unavailable sharpness estimate. Other misses were the weakest flicker, hold, noise and saturation, plus the first two shadow levels. Several cases fall below current advisory thresholds. This challenge set is diagnostic and does not estimate production accuracy. The study still confounds camera profile and split.

Full verification passed with the macOS 26.5 SDK, including 64 validator tests in 34.404 seconds. Both new modules passed Ruff checks.

## Cinematic windows and optional judges

- Phase 11 used a generated 96-frame pair with a cut injected in only one input. The middle window became unavailable, the final window remained measurable and existing output was protected. Short clips, duplicate times and timeline mismatch were rejected.
- Local identity controls compared each clip with itself. Rec.709 DJI 0501 (3840×2160, 348 frames) completed in 30.95 seconds. D-Log DJI 0356 (3840×2160, 259 frames) completed in 38.51 seconds after correcting the catalog lookup. All three windows per clip had zero reported deltas. These runs measure repeatability, not accuracy against an independent color reference.
- Phase 12 tested strict loading and CPU inference with generated CLIP-shaped tensors and seven synthetic scoring heads in the existing isolated environment. Two identical inputs produced identical finite results. The optional test uses no trained weights.
- Phase 13 tested sheet ordering and rubric handling with mocked MLX responses. Invalid answers and order-dependent preferences were checked. No trained Qwen responses were collected.
- Full verification with the macOS 26.5 SDK passed, including 68 validator tests in 37.522 seconds. Ruff passed on the new modules and optional worker test. See [commands and limitations](docs/cinematic-models.md). No trained-model quality or performance conclusion is available.

## Qwen 4B offline smoke test

The local Qwen3-VL-4B-Instruct-4bit checkpoint ran with MLX 0.32.5 and mlx-vlm 0.8.4. A 96-frame testsrc2 clip was compared with a washed-out variant (FFmpeg eq brightness 0.32 and saturation 0.15) and with itself. The declared intent was to preserve rich colors, black levels and highlight detail. The model chose the original in both orders against the degraded variant and returned a tie in both orders for identical images. The two judge stages took 5.62 and 5.21 seconds. Worker peak RSS was 3.19 and 3.47 GB, excluding untracked GPU allocations. These tests exercise the installed 4B checkpoint on three sampled frames per side. They do not measure real-scene preference accuracy.

## Phase 12 trained VADB and installer checks

The authors' encoder and two GitHub scoring checkpoints totaled 773,003,614 bytes. The Git object IDs for both heads matched the pinned upstream tree. The installer pins the SHA-256 of each retrieved file. No VADB dataset was downloaded. Torch 2.15.0, torchvision 0.29.2 and timm 1.0.32 ran on CPU.

All seven VADB deltas were zero on identical synthetic inputs. On the Phase 13 washed-out variant the original overall score was 3.6314 and the candidate 3.2160. Composition also changed by −0.5042 despite unchanged geometry. Attribute heads can respond to unrelated changes. Do not interpret a score change as a causal diagnosis.

A sequential offline run reproduced the exact VADB scores and Qwen chose the original. VADB took 3.30 seconds with worker peak RSS of 1.47 GB and Qwen took 6.09 seconds with 1.62 GB RSS. These figures exclude untracked GPU memory and do not establish preference accuracy.

Both installer commands reused existing environments and verified real checkpoints. The Qwen release configuration and tokenizer files matched the recorded hashes, and the weights matched the published LFS SHA-256. Synthetic installer tests cover staging, reuse, checksum failure and preservation of preexisting files. Fresh dependency installation and a second full Qwen download were not exercised.

Full verification passed with the macOS 26.5 SDK, including 70 validator tests.

## Phase 14 paired evaluation and Phase 15 regression

The standalone validator ran 75 tests in 39.174 seconds. Full verify.sh with SDK 26.5 passed including 75 validator tests in 53.052 seconds. Clip-advisor passed 41 standalone checks with model downloads disabled.

- Replayed one local two-judge report for the synthetic washed-out comparison. Both chose the original. Human agreement and fusion were unavailable. A temporary simulated four-session calibration and six-session evaluation CLI check produced a paired advantage interval of [0, 0] and retained the baseline. These are contract tests only. No real preference labels were supplied.
- Six deterministic feedback controls passed. Only the corrected retry was selected. Final veto, clipping, missing numerical evidence, unchanged output and repetition produced no selected grade. Tests cover missing positive gain, leakage, changed calibration, changed model provenance and overlap in saved decisions.
- Audited reports/loop-teal-0352, a five-attempt local DJI report. No audit inconsistencies were found. HUMAN_REVIEW_REQUIRED remains unchanged. The end-to-end synthetic grade test checked an accepted cube and detected deliberately overlapping timestamps. These checks establish report consistency and bounded behavior on fixtures. They cannot establish real-world acceptance accuracy.

Reproduce with [the guide](docs/evaluator-comparison.md). Only the synthetic controls and tests are available without locally generated reports.
