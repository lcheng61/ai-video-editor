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
