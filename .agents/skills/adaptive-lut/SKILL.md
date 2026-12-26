---
name: adaptive-lut
description: Optimize a look with held-out frames and style constraints using the local color engine. Use for clip or directory and a verified look.
---

# Optimize a look with held-out frames and style constraints

Input — Clip or directory and a verified look. Output — grade.cube, adaptation.json and review.html. Work from the repository root after
`./setup.sh`. Requires FFmpeg, FFprobe, requirements.txt and the shared
Technical Colorist, Video Inspector and Video Quality scripts. See
[workflow and settings](../../../docs/color-engine.md) before selecting profiles.

```sh
.venv/bin/python3 .agents/skills/adaptive-lut/scripts/run.py "$HOME/workplace/videos2" --suffix _D --adaptation faithful
```

Use --help for options. Keep all media and previews on this Mac. Return only
compact numbers and decisions. The command may write local reports and cache
without approval. Never overwrite originals, publish assets or assume rights.
Use lut-library --init for missing original designs. If a check fails, inspect
the reported path, permissions and exact recording mode before retrying in
a new output folder. Never force a conflicting transform or stack Log conversions.

Run `.venv/bin/python3 .agents/skills/adaptive-lut/scripts/test_adaptive_lut.py` for an isolated synthetic test.

Add `--preview` (alias `--edit`) to open the result in LUT Studio — a local
browser tool pre-loaded with the clip, vendor LUT and creative look, for
interactive visual review or hand-tuning the correction sliders. Only
supported for a single clip, not a directory. The CLI pauses at "Press Enter
here when you're done reviewing" until you close the review; it serves only
the specific clip/LUT/JSON files involved, bound to 127.0.0.1. See
[lut-studio](../lut-studio/SKILL.md) to reopen a past report folder the same
way without rerunning the optimizer.

For an independent technical screen of a local rendered file use [Video Quality Validator](../video-quality-validator/SKILL.md). For an independent mathematical signature check, keep adaptation.json beside grade.cube and use validate-lut with the same source and original look. A preserved signature does not approve the grade.

## Independent adaptation checks

Run `.venv/bin/python3 -m color_engine.cli adaptive-lut clip.mp4 --look Original/teal-orange.cube --closed-loop --max-attempts 5 --budget-seconds 300` with a compatible installed look. This combines adaptive-lut and video-quality-validator. Read validation_decision.md and validation_decision.json before using grade.cube. A successful batch item can contain the original grade when improvement is uncertain. Validate any rendered export separately.

Test with `.venv/bin/python3 -m unittest discover -s tests -p validator_checks.py -k ClosedLoopChecks`.

For a five-way blind comparison on separate calibration and evaluation sets, run `.venv/bin/python3 -m color_engine.study prepare --help`. This uses video-quality-validator measurements independently of optimizer losses. The study compares in-memory grades and never updates optimization settings or approves exports. Follow the README preference workflow. Only the human reviewer may supply real votes.

For a saved closed-loop grade, run `.venv/bin/python3 -m quality_engine.regression reports/grade-folder --out reports/loop-audit.json` with the directory containing validation_decision.json. Inspect any failures before using the LUT. Phase 14 preference comparisons are separate from retry inputs. See [the evaluation guide](../../../docs/evaluator-comparison.md).
