# End-to-end cinematic grading benchmark

Phases 9 and 10 implement the first local runner for the 16 GB Mac. The broader protocol below describes the target system. It operationalizes [Cinematic Intelligence Engine](CINEMATIC_INTELLIGENCE_DESIGN.md), especially sections 4, 8 and 9, and the [independent review](../validation/REVIEW_RESPONSE.md).

## Decision to test

For the same shot and requested look, does the selector choose a safe, visually preferable version more often than simply keeping the original LUT? Separately, can it identify the specific time and cause of degradation? A model can rank beautiful scenes highly while failing to distinguish two grades of the same scene.

Run without votes by default. Measure known defects, signal preservation, intent constraints, evaluator stability and machine preferences. Leave human agreement, professional percentiles and subjective usability unavailable until independently measured. Never send machine votes to the human study or use a judge's own decisions as labels. The run writes recommendations and local diagnostics only.

### Starting evidence

The saved eight-clip Teal and Orange study in reports/phase8-review selected the original look eight times. Of 24 attempted adaptations, 22 requested review for insufficient consistent improvement and two were rejected for artifact risk or protected lighting. One failed the style gate. Five shots had five distinct preview sets, one had three and two had two. These are historical sampled results, not a rerun with the latest code. Calibration contained only Rec.709 and evaluation only D-Log. Use this run for plumbing only. Report identical outputs separately from changed candidates that miss a threshold.

## Corpus and controls

1. **Deterministic fixtures** on every change. Generate tagged 8/10-bit SDR ramps, hue wheels, known patches, moving textures and synchronized flash/audio ticks. Keep a clean reference. Inject one defect at a time at three strengths, recording affected PTS intervals and masks. Include wrong range, double conversion, channel swaps, clipping, posterization, blur, ringing, noise, flicker, frozen/dropped frames, shuffled order, audio drift and missing audio. Reject corrupt inputs and nonfinite evidence. Use existing validator fixtures and encoding benchmark.
2. **Recovery challenge** on each release. Create a known, unclipped exposure or tint perturbation in a declared working space, then offer unchanged, exact inverse and wrong-direction corrections before the same creative transform. Verify the inverse against the clean graded reference independently. Score correct selection, abstention and mistaken acceptance separately. Also run the actual optimizer without supplying the inverse to distinguish failure to generate a fix from failure to select one. Exclude destructive clipping from reversible trials.
3. **Negative controls** include identical copies, static holds, intentional fades, silhouettes, warm sunsets, saturated neon, soft focus, grain, monochrome, lifted blacks and handheld motion. Require no invented gain for duplicates. Measure false alarms by intent. Include both clean and defective versions of each control.
4. **Real-camera pilot** with at least 20 independent originals spanning daytime, mixed lighting, water, sunsets, faces, night and difficult exposure. Start with one fixed look. Repeat with Natural, Cinematic, Teal and Orange, Golden Hour, Vintage and Monochrome where verified and compatible. Keep look comparisons within intent. Report unsupported pairs.
5. **Scale study** toward 240 independent shots across the six scene groups in section 9 of the design. Group by session, scene, location and source family before splitting 60/20/20 for development, calibration and locked evaluation. Stratify by verified profile, motion and lighting. Keep all trims, grades and perturbations of a source together. Reject overlapping groups. Flag missing strata and test a later shooting session separately. Count independent shots and sessions alongside total renders.

## Proposed runner contract

One local manifest pins source SHA-256, session, split, scene, declared intent, profile evidence, conversion and look digests, signal contract, expected edits, seed, resource budget and permitted models. Freeze the code revision, policy, environment, model/checkpoint hashes, prompts, sampling and thresholds before evaluation. Store references and answers separately from blinded judge inputs.

| Step | Automated operation | Reuse and missing pieces |
|---|---|---|
| 1. Preflight | Check free space, tools, licenses, source hashes, decode, cadence, audio, range and profile. Block unknown transforms. | quality_engine.integrity and color_engine.registry. Add a manifest validator and dependency inventory. |
| 2. Sample | Decode once per shot where practical. Persist actual presentation timestamps, stream IDs and decoded frame ordinals. Partition optimizer, selection and untouched final windows without overlap, including temporal model context. | Extend color_engine.study beyond seek times. Keep repeated content at distinct times. Abstain on insufficient footage. |
| 3. Generate | Evaluate technical display baseline, original professional LUT, faithful, balanced and adaptive. Include the actual closed-loop winner as a policy result. Add a custom grade only when specified. | Reuse study, pipeline and loop. Use verified SDR transforms, 65³ for 4K, single conversion for combined looks. Never guess a Log family. |
| 4. Blind | Render identical PTS windows in float or high precision. Assign opaque IDs, strip identifying text and names, randomize order with a saved seed. | Add contiguous motion windows to existing previews. Group exact duplicates across all evaluated samples and identify near ties separately. |
| 5. Judge | Apply the assessment matrix below. Run each model sequentially with identical display transforms, same windows and recorded native sampling. | Reuse VQVE and add optional adapters only after approval. Missing evidence stays null with reason. |
| 6. Decide | Freeze the shortlist on selection windows. Evaluate the locked winner once on fresh windows. On failure retain the safe baseline or request review. | Record the gate that excluded each candidate. Never retry on the final set. A separate offline audit may score all locked alternatives without feeding back into selection. |
| 7. Deliver | Test a native-resolution render against a same-edit, same-grade high-quality master. Decode both fully and verify originals again. | Use validate-export only after explicit grade equivalence and alignment. Add an independent Resolve reference lane when available. |
| 8. Report | Produce per-shot evidence, worst intervals, coverage, resource costs and paired policy comparisons. | Extend existing JSON, CSV and HTML reporting with a run manifest, candidate table, pair table and failures ledger. |

## Assessment matrix

| Question | Machine evidence | Limit |
|---|---|---|
| Did the grade improve the shot? | Within-shot comparisons against original, highlight/shadow detail, clipping, neutral confidence, hue/chroma changes, local contrast and optional aesthetic rankings | Preserve declared night, sunset and stylized intent. Exposure estimates require a known signal domain. |
| Did it keep the look? | Isolate creative transform from technical correction. Compare ramps, hue wheels, split toning, skin patches, black lift and contrast with quality_engine.style and artistic. | Unknown combined baseline prevents isolation. Actual skin appearance needs reliable masks. |
| Is the scene cinematic? | Separate composition, lighting, harmony, depth, movement, temporal coherence, mood fit and technical quality. Track saliency, horizon, relative depth and motion only with validated detectors. | Report unavailable attributes. Treat geometry and camera movement as source context. A LUT cannot repair framing. |
| Does motion hold up? | Inspect continuous native-cadence windows around transitions and full-length finalists. Measure cuts, flicker, freezes, color jumps, motion-compensated residuals and adjacent-shot mismatch. Inspect spatial artifacts in native crops. | Report confidence and flagged intervals. Schedule full scans for release, label sampled coverage in quick runs. |
| Does Resolve agree? | Compare a trusted Resolve render with matched transform order, interpolation, range, tags and timing. Use known patches, compatible display-space Delta E and channel residuals. | Independent reference creation requires a validated local workflow or one-time manual export. Mark unavailable otherwise. FFmpeg can cross-check LUT application separately. |
| Did encoding preserve quality? | Check audio content and sync, frame accounting, resolution, bit depth and timing. Measure PSNR, SSIM and available VMAF, MS-SSIM and CAMBI on aligned matched exports. | Keep these metrics out of artistic ranking. Record model and signal domain. |
| Does the product work reliably? | Script clean setup, CLI workflow, viewer interaction where accessible, incompatible inputs, interrupted writes, resume, duplicates, storage exhaustion in an isolated test area and deterministic reruns. | Report task completion, errors, clicks and time. Human comprehension still requires users. |

## Evaluator tournament

- **Baselines** include retain-original, each fixed adaptation mode and the current independent rule. Compare both ability to generate a viable candidate and ability to choose among viable candidates.
- **Available optional channels** include DOVER aesthetic and technical, Apple Vision, MUSIQ and FAST-VQA when configured. Count DOVER technical and FAST-VQA as correlated evidence. Log availability per clip. No model downloads during runs.
- **Proposed challengers** are VADB-Net attributes and a pinned local Qwen3-VL rubric from the design. Verify rights, memory and runtime before installation. Run the core benchmark without an LLM. For pairwise critique, swap A/B order, allow ties and abstentions, ignore instructions embedded in footage, validate structured output and flag inconsistent reversed decisions. Repeat with intent withheld and supplied. Keep identical frame budgets as a sensitivity check.
- Compare all distinct pairs in the pilot. Five unique variants give ten unordered pairs per shot per look. Measure technical and aesthetic preferences separately. Include failed candidates in diagnostic trials only. In normal runs shortlist safe candidates first. Never average raw scores across models. Freeze tie tolerances from repeated controls on calibration data. Report a diagnostic machine favorite for each judge and retain conflicting votes for review.

## Scoring and release rules

| Endpoint | Denominator and decision |
|---|---|
| Safety | Count unsafe approvals over all known unsafe trials. Require zero on the defined corpus and all deterministic integrity tests passing. Missing required checks block a pass. |
| Useful recovery | Correct inverse wins divided by all verified reversible challenges, including abstentions. Also report decisive accuracy and coverage. Compare against always retaining the original. |
| Detection | Precision, recall and false alarms by defect and severity. Match predicted and injected intervals one-to-one with temporal intersection over union at least 0.5. For isolated single-frame defects allow one frame tolerance and report timing error. |
| Stability | Identity false wins, reversed-order consistency, repeatability, strength ordering, invalid responses, nulls and model disagreement per scene. Target at least 95% valid structured responses separately from useful coverage. |
| Real-shot selection | Report original retained, no distinct adaptation, style rejection, insufficient gain, safety rejection and unavailable results separately. Track paired deltas by source, intent and profile. Machine agreement is descriptive. |
| Optional external calibration | On independently labeled held-out groups report within-shot non-tie accuracy, ties, coverage, top-two agreement, Spearman, Kendall tau-b and calibrated Pearson where defined. Section 9 proposes 0.70 pairwise accuracy and 0.60 SRCC as exploratory targets. No labels means no human accuracy result. |
| Cost | Record cold and warm median and p95 seconds per source minute, peak process-tree memory, disk, retries and completion by hardware and mode. |

Average pairs within shot and look before averaging shots. Bootstrap paired policy differences by independent session with a fixed seed and report 95% intervals, paired counts and missingness. With too few sessions report descriptive counts only. Never tune on the locked split. Consider fusion only if independent labels show a positive lower confidence bound against the best single evaluator without weaker safety.

## Running Phases 9 and 10

From the repository root after setup, choose a fresh directory for each experiment.

```sh
source .venv/bin/activate
python3 -m quality_engine.benchmark --out reports/synthetic-01
python3 -m quality_engine.benchmark --study reports/my-study --out reports/assess-01
python3 -m quality_engine.benchmark --study reports/my-study --out reports/assess-01 --resume
```

The first command stands alone. The second needs a [prepared study](../README.md#phase-8-blind-preference-study). The third demonstrates restart. The output directory must be outside the input study. An interrupted run can reuse completed per-clip and synthetic checkpoints with matching input, source code, configuration and library version fingerprints. Final files are published through local hard links without replacing an existing file. Use a filesystem with hard-link support. Invalid study data stops the run. A successful process exit means the measurements completed, even when detectors miss injected defects.

| Local artifact | Interpretation |
|---|---|
| run.json | Resume contract. Preserve the original study for provenance. |
| benchmark.md and benchmark.json | Human-readable tables and machine counts. Time and peak process RSS describe the initial scoring run, excluding study preparation. CLI output on resume measures that invocation. |
| Source digest JSON files | Saved selection, optimizer reasons, style and validator evidence, and pair deltas under data. |
| pairs.csv | Ten rows per source. Each value is the right mode minus the left in normalized display units. The same_preview flag refers to three preview images. Distinct pair counts collapse matching preview sets within each shot. |
| challenges.json | Under data, find the random seed, recovery decisions, absolute errors, detector thresholds and temporal events. Unavailable results count toward the total and never count as hits. |

**Phase 9** checks the manifest, source identities, published study digest, preview grouping metadata, ordered sample times, frame averages and saved selection. The mean check allows 1e-7 absolute rounding error. It replays the existing eligibility and gain ranking over stored validation statuses. It does not decode the originals, verify the PNG bytes, rerun the latest frame evaluator or establish distinct decoded PTS. Results are historical. Human agreement stays null.

**Phase 10** uses seeded in-memory display RGB fixtures. Additive brightness and red/blue offsets of 0.015, 0.030 and 0.045 remain inside the unit domain. The blind selector sees three anonymous transforms in both orders and abstains without a unique eligible winner. Score against the original clean array only after selection. Compare the balanced optimizer on a 17³ synthetic identity LUT with separate three-frame training, holdout and test sets. Report mean absolute RGB error in normalized units. Improvement requires a decrease greater than 1e-6. This measures display offsets, not physical exposure or real-camera tint recovery.

Three levels of each of eleven signals exercise temporal events, native spatial measurements and color thresholds. Hold and blackout require interval overlap of at least 0.5 IoU. Flicker and tint pulse use event presence. A short hold classified only as a duplicate misses the freeze target. Negative controls test temporal alarms only. Strength is ordinal, not a common perceptual scale. No additional AI models run. Full encoded-file integrity, audio, Resolve matching and the multi-model tournament remain separate work.

Existing checks available now from the project root

```sh
.venv/bin/python3 .agents/skills/video-quality-validator/scripts/test_validator.py
.venv/bin/python3 tests/benchmark_encoding.py
.venv/bin/python3 -m quality_engine benchmark --models dover fast musiq
```

These run separate checks. The last command probes configured models. None implements the proposed tournament yet.
