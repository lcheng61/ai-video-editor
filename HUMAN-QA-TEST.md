# AI Video Editor

## Local analysis v1

Installed the repository skill with FFprobe metadata and streaming PySceneDetect cuts plus OpenCV sharpness, translation jitter and exposure metrics. VideoToolbox decoding falls back to software at startup.

Skill validation and local synthetic tests passed for UHD metadata, a known cut, highlights, blur, shake and source integrity. Resolve Free compatibility is screened against published limits. Import and playback in Resolve 21.2.1 and real DJI recordings remain untested.

**Manual test:** `python3 .agents/skills/video-inspector/scripts/inspector.py "/Users/liangcheng/workplace/videos/DJI_20261115144117_0498_D.MP4" --out reports/inspection --suffix _D`

Run from checkout root with a user-selected file or directory. Optional `--detect-profile --mode balanced` for camera tags and 12 samples, or add `--recursive` for batch folders.

## Smart trimming

Added smart-trim for local fixed, range and quality-based edge cuts. Manual mode plays the original and proposed range from source before asking for each approval. Explicit auto mode skips review. Stream copy preserves video resolution and originals.

Skill validation, analysis regression tests and synthetic UHD tests passed including decline, replay simulation, audio timing and overwrite protection. FFplay ran with dummy video and audio drivers on synthetic media. Visible playback, real DJI clips and Resolve import remain unverified.

**Manual test:**
```sh
source .venv/bin/activate
python3 .agents/skills/smart-trim/scripts/trim.py --input "/local/raw" --dry-run
python3 .agents/skills/smart-trim/scripts/trim.py --input "/local/raw" --mode manual
```

- `--dry-run` shows detected cuts without export
- `--mode manual` opens native macOS review window per clip; user approves each trim
- Add time options: `--start 3 --end 5` to remove seconds, or `--from 00:15 --to 01:30` to keep a range
- Run `python3 -B .agents/skills/smart-trim/scripts/test_trim.py` for synthetic tests

## Single-window trim review

Manual mode uses a local Swift AppKit and AVKit player with before/after playback, scrubbing, keyframe handles, separate edge explanations and explicit save. Both modes now write a sibling _trimmed file and skip existing outputs. Native compilation and synthetic 4K checks passed for adjusted export, cancellation, audio duration, repeat runs and source integrity. Interactive controls require user review on the Mac.

## Portable skill setup

Added repository setup, Python dependency ranges, shared agent instructions, a skill index and media ignore patterns. The verifier checks skill metadata, compiles the Swift reviewer and discovers standalone synthetic tests across skills. The Swift module cache lives inside the ignored virtual environment for sandboxed verification.

Both skill definitions validated. A fresh Python 3.12 environment and a repeat setup passed local synthetic analysis and 4K trim checks on Apple Silicon. Other agent applications and other Macs have not been tested.

## Batch review and analysis reuse

Added live clip counts, batch progress, background scan percentages, a waiting panel, source dimensions, fps and verified export dimensions. One worker analyzes ahead while manual playback and approval remain sequential. Versioned local suggestions are shared across dry runs and reviews. Changed or unreadable entries trigger fresh analysis.

Synthetic checks covered cache hits, invalidation, background ordering and 4K output. A native UI smoke test checked the waiting panel, live status and UHD labels. An initial timed close stalled, so the viewer now terminates explicitly on close. The subsequent Skip test exited successfully.

## Local evaluation of codex-video-skills v0.2

Copied and extracted the archive separately without installing or modifying the three skills. All skill definitions validated. Isolated synthetic tests passed for 4K Rec.709 inspection, sampling modes, blur discrimination, six 33³ LUTs loaded by FFmpeg, profile checks, a simulated conversion chain, batch filtering, failure isolation, original checksums and all three Streamlit AppTest workflows.

Two findings need review before integration. Inspect and quality produced identical reports without automatic review flags. The 480×270 preview padding distorted portrait measurements. A uniform gray 9:16 clip measured 68.3% near-black with gamma 0.85 versus 1.15 for identical gray in 16:9. Exclude padding from measurements and grading. Real DJI Log conversion and Resolve import remain untested.

## Five-skill integration

Installed video-inspector, video-quality and technical-colorist alongside the analysis and trim skills. Inspector reads metadata only. Quality and grading share numeric summaries measured on autorotated frames without padding. The screening score counts samples without brightness or detail flags. Smart Trim shares the metadata reader and cache helper but retains its own motion analysis. The native player supports matched silent before/after grading excerpts. The local v0.2 source archive and results are excluded from Git.

Fresh setup, all five skill validators, automated tests and a native synthetic playback check passed. Tests include rotated and portrait sources, 4K metadata, cache reuse and invalidation, six LUT presets, profile checks and simulated Log conversion. All five local DJI originals passed inspection, 12-sample screening, a second cached run, identity-LUT motion preview generation and SHA-256 integrity checks. Actual grading requires confirmation of recording profile. Resolve import and camera-specific Log conversion remain unverified.

## Recording profile inspection

Added optional camera metadata checks, cached brightness, saturation and contrast distributions, ordinal evidence ratings and temporary native comparisons with local candidate LUTs. Metadata-only inspection remains the default. Unknown DJI numeric fields are not assigned a mode. Confirmation is required before grading.

All verification checks passed, including explicit and conflicting tags and synthetic candidate rendering with a stand-in for the window. All five originals returned unknown after 12 samples each. The Pocket 4P schema was present without a recognized recording mode tag. No camera conversion was applied. Official LUT downloads were unavailable during testing.

## DJI LRF companions and camera gamma

Added same-stem MP4/LRF pairing with timing, geometry, frame-rate and camera metadata checks. The inspector now recognizes DJI ColorGammaSxS and reports white balance, tint, camera model and lens without collecting serial numbers in reports. Preliminary scans and manual playback can use matched LRFs. Original-only verification, auto trimming, grading and export remain available independently of LRFs.

All five local pairs matched and reported Rec.709 from the camera tag. The quality run reused all five preview summaries. A scene scan mapped the first clip to the original 619 frames. Synthetic checks covered mismatch, corruption, bypass, correct export resolution and frame rate, and grading source. A local synthetic AVKit test switched from preview to original and back. Full verification passed.

## Multidimensional video quality

Video Quality now samples short consecutive bursts, reports exposure, detail, stability, focus variation, flicker, noise and neutral-color balance, and adds advisory framing metrics. The weighted technical score includes per-dimension coverage. Reports preserve the previous clean sample percentage and list review times. Scores are screening heuristics on reduced frames.

The repository suite passed, including synthetic comparisons for jitter versus panning, flicker versus fades, focus changes, noise, color shifts, frame edges, missing evidence and caching. Detailed runs on five original/LRF pairs and a cached original repeat succeeded. Original inspection flagged one possible color cast. No corrections were applied.

## Project and skill guides

Reorganized the project README around installation, a first local run and a linked guide for each of the five skills. Each skill README covers inputs, commands, outputs and review limitations. Verified relative links and shell syntax across all six guides. The full verification suite and noninteractive examples for each skill passed with local synthetic footage.

## Video Quality field test report

Published a separate scoring upgrade guide with the five-clip DJI comparison, review timestamps, limitations and reproduction commands. Cross-checked the score tables against the saved original and LRF reports. The full verification suite passed.

## Side-by-side grading preview

Technical Colorist now plays a synchronized left/right comparison with capture tags, conversion and creative LUT names, frame measurements, 16 looks and a local creative cube picker. Apply & replay regenerates the current clip’s grade. Inspector retains candidate review. The full verify.sh suite passed, including Swift compilation and synthetic portrait comparison. A simulated change to noir updated the report. Interactive Mac playback and real camera footage remain untested.

## Batch scene advice

Added Technical Colorist report-only and recommended grade modes with per-clip capture metadata, Vision scene and people cues, numerical recommendations, alternative looks and brightness review times. Preview supports applying, resetting and customizing suggestions. Vision failure leaves numerical measurements available. Adjusted the gradual brightness threshold to 20 percentage points after checking five local DJI originals. All 60 Vision samples completed. No originals were changed.

Full verify.sh passed, including synthetic batch isolation, gradual brightness changes, profile conflicts, Vision fallback and Swift compilation. Simulated preview actions passed. Interactive playback remains unverified.

## Batch grading walkthrough

Added a seven-step guide to the main README covering profile inspection, advice, interactive adjustments, unattended batch grading and matching LUTs to Resolve clips. Checked the shell examples with zsh -n.

## Grading preview launch fix

Reproduced the SwiftUI VideoPlayer superclass crash with synthetic media. Using AVPlayerView directly links AVKit and restored visible playback in a self-closing Mac smoke test. Added a dependency check to verify.sh, a clearer preview exit error and timestamped batch examples. Full verification passed.

## In-place grading replay

Apply & replay, recommendations and reset now update the active player for each clip. A progress overlay covers rendering. Failed LUT loads keep the prior comparison available. A synthetic Mac smoke test confirmed two replays in one window and the last applied grade in the report. Added automated coverage for the persistent session and invalid LUT recovery.

## Automatic profile selection and camera LUT library

Technical Colorist defaults to explicit recording metadata per clip and timestamped outputs. Mixed batches select Rec.709 or a model-specific registered D-Log, D-Log M or D-Log 2 conversion. Local cube copies are checked against their registration checksum. Missing or conflicting profiles and missing conversions produce individual errors. Manual profile and new output overrides remain available.

Full verify.sh passed, including synthetic mixed profiles, altered cubes and output isolation. Metadata checks found five Rec.709 originals and three PP-041 D-Log originals. No matching vendor cube was available locally and DJI download pages returned 404. Real Log grading remains unverified.

## Central LUT library and comparisons

Technical Colorist now scans ~/LUTs recursively, records provenance and checksums, separates input conversions from combined and Rec.709 looks, and uses OpenColorIO and FFmpeg tetrahedral interpolation. Batch JSON selections and the native viewer support per-clip intensity and same-frame comparisons. Optional ProRes HQ export uses 10-bit samples at source resolution.

The local inventory contains 27 files with 26 unique hashes. The renamed D-Log copy matches the Pocket 4 file. Pocket 4P D-Log remains without a matching conversion. The Mac smoke test opened an original, the DJI D-Log 2 reference and two community looks on a synthetic frame. The full verify.sh suite passed, including cube validation, interpolation, color order, mixed profiles, source checksums and 4K 10-bit export. No vendor LUTs or footage are included in Git.

## Missing conversion review

Interactive auto mode now plays an original excerpt when a declared Log conversion is missing. The viewer compares candidate stills, excludes other Log variants, restricts camera mismatches to preview and requires explicit confirmation before saving a compatible pairing. Skip removes temporary media and advances the batch. Advice-only and unattended runs keep their missing-conversion errors.

The full suite passed. A self-closing native test played synthetic footage and a scripted review verified temporary previews for all three videos2 clips without registering a LUT. Disabled inherited drop-frame timecode on the 24 fps preview and verified the resulting six-second proxy.

## Verified Pocket 4P D-Log V1.0 compatibility

Corrected the prior Pocket 4-only classification. DJI’s Pocket 4P V1.0 standard 33-point file matches the local Pocket 4 reference byte for byte. The catalog recognizes this shared digest for both models and limits V2.0 to PP-041. D-Log M and D-Log 2 remain separate. Added the verified standard D-Log 2 reference to the local library and prefer it over Vivid. The catalog now reports neutral-ramp and range diagnostics. See the Technical Colorist guide for primary download links and validation references.

The initial three-root scan found 76 cubes including 21 project grades. All 55 remaining instances matched Git blobs from the requested public repositories. Reviewed upstream source without executing or vendoring it. Verified advice and recommended preview generation on 0352, 0354 and 0356 with a scripted player for preview. All verify.sh checks passed. Local LUTs, audit data and footage stay outside Git.

## Copyable grading recommendations

Added Copy Recommendations for the full applied grade and advice text, a standard Edit menu for selected text, and an explanation when no additional library LUT matches. A synthetic Mac test verified 3,500 characters including offscreen content on an isolated pasteboard.

## 65-point grading for 4K

Generate 65³ grades for originals with a long edge of at least 3840 pixels, including portrait and DCI 4K. Display the grid size in the viewer. Full verification passed. Temporary runs on all three 3840 × 2160 videos2 clips confirmed 274,625 entries per grade from the unchanged 33-point DJI conversion.

## Adaptive LUT engineering

Added nine local skill entry points, shared float color engine, SQLite registry, verified pack identifiers, mathematical signatures, original designs, shot-aware profiling, ranking, anchor matching, HTML comparison and gated per-clip optimization. Documented commands and provenance in docs/color-engine.md and docs/lut-sources.md. Library scan found 46 distinct eligible looks across compatible profiles. No footage, reports or third-party cubes committed.

Full ./verify.sh passed including synthetic 10-bit profiling, independent interpolation, combined conversion isolation, domain parsing, near-duplicate grouping, protected dark scenes and held-out rejection. A local test on three 4K PP-041 D-Log clips exported three 65-point Natural grades. Two passed adaptation gates and one retained the original pipeline. Resolve import and visual approval remain untested. The engine uses display-referred corrections, a static LUT per clip and no video encoding.

## Independent video quality validation, Phases 0 and 1

Audited shared tools and model options. Added video-quality-validator, quality_engine and 12 synthetic tests. Implemented standalone, comparison and delivery screens using FFprobe timing and audio checks, optional SHA-256, verified display transforms, sampled color metrics and paired patch CIEDE2000. No new dependencies. Full verification passed. One local 4K DJI clip took 2.088 s quick and 77.395 s professional. See TEST_REPORT.md for limits. Native spatial and temporal controls are next.

## Video quality validator Phase 2

Added native crop and original-cadence temporal screens to Professional. Updated metadata timing, issue reporting, preset thresholds, tests, skill references, architecture and workflow. The 21 validator tests and full verification passed. A 41.44-second 4K clip took 101.656 seconds, with 1,242 temporal frames and 36 native regions. No review interval was flagged. Insufficient isolated edges left halo evidence unavailable. See TEST_REPORT.md for controls and limitations. Phase 3 will require validated same-grade alignment before reference scoring.

## Video quality validator Phase 3

Implemented gated SDR reference scoring, frame alignment checks, native VMAF, PSNR, SSIM, MS-SSIM and CAMBI, percentile reporting and severity-ranked intervals. Added a seven-case reproducible benchmark and verified all 28 validator tests plus ./verify.sh. No new dependencies. See TEST_REPORT.md for the 10-bit gradient blind spots and synthetic UHD results. Real delivery calibration remains open. Phase 4 will evaluate LUT preservation independently.

## Video quality validator Phase 4

Added validate-lut with multi-candidate comparison, independent style checks, recipe reconstruction, source identity and disjoint sample selection. Reused the pure grading pipeline and fingerprint components. All 37 validator tests and ./verify.sh passed. On 0352, Faithful and Balanced Teal and Orange passed. Adaptive exceeded the provisional synthetic gamut limit without sampled footage excursions. See TEST_REPORT.md. Human review remains required pending Phase 5.

## Phase 5 · Independent LUT feedback

Added opt-in closed-loop grading, independent technical gates, serialized signature checks, bounded feedback, one-time final testing and local decision reports. Existing dependencies suffice. Full verification passed including 45 validator tests. DJI 0352 retained its original look after five attempts in 79.17 seconds. See TEST_REPORT.md for limitations. Next is Phase 6 project review and resumable batch inspection.

## Phase 6 · Project review

Added offline review pages and resumable project validation with per-clip LUT mappings, issue navigation, sampled scopes, priority stills, comparison controls and local decisions. Existing dependencies suffice. All 48 validator tests and ./verify.sh passed. Three DJI clips took 14.348 s in Quick and 0.326 s on resume. See TEST_REPORT.md for scope. Next is Phase 7 optional model evaluation subject to licensing and approval for large installs.

## Phase 7 · Built-in Apple Vision option

Added advanced_ai mode, bounded preview reuse, sequential Swift inference, CPU fallback, a synthetic benchmark and advisory report and viewer output. No new installed dependencies. Full verification passed with 51 validator tests. DJI 0352 recorded 12 scores in 0.145 s of inference. See TEST_REPORT.md. External perceptual models remain deferred pending rights and installation approval. Phase 8 still requires representative calibration clips and independent human judgments.

## Phase 7 follow-up · External models

Installed and tested DOVER, FAST-VQA-B and MUSIQ KonIQ locally in an isolated environment. Added explicit model selection for validation, comparisons, batch and synthetic CPU versus MPS benchmarking. All three ran on DJI 0352 and the moving fixture. See docs/local-vqa.md for license limits, shared technical weights and reproduction steps. All 55 validator tests and repository checks passed with the installed 26.5 SDK. The default 27.2 SDK lacks the SwiftUI macro needed by Compare.swift. No system toolchain change was made. Real preference calibration remains pending.

## Phase 8 · Blind pilot prepared

Implemented prepare, freeze and score in color_engine.study. Generated local Teal and Orange comparisons on eight original 4K clips, five for calibration and three for evaluation. Three new tests passed and all 58 validator tests passed with the installed 26.5 SDK. No new dependencies. Human votes are pending. Expand to about 20 independent clips with scene tags and balanced profile coverage before drawing conclusions. See README.md and TEST_REPORT.md.

## Algorithms and methodology white paper

Added ALGORITHMS_AND_METHODOLOGY.md and a README entry. The implementation baseline is a6d44a8. The paper traces camera and LUT compatibility, ten loss terms, independent checks, export alignment, optional models and blinded preference scoring to code and experiments. Verified local links, anchors, equation delimiters, probe counts and worked examples. Full verification using the installed macOS 26.5 SDK passed including 58 validator tests. Documentation only. Preference agreement still requires human votes.

## Independent audit handoff

Added INDEPENDENT_AUDIT.md and linked it from the README. The brief identifies the original 5957e53 baseline, independent tests, known limitations and evidence required for each verdict. Verified local links and anchors. Full repository verification passed with the installed macOS 26.5 SDK, including 58 validator tests. The independent audit itself remains for the reviewer.

## Independent review regressions

Reviewed ChatGPT and Claude findings at 32d2149. Reproduced NaN and duplicate-time approvals and added review gates. Added an independent interpolation fixture, a retry deadline regression and encoding benchmark assertions. See [the response](validation/REVIEW_RESPONSE.md) for evidence and remaining integration work. Full verify.sh passed with macOS SDK 26.5 including 62 validator tests. All seven synthetic encoding cases passed separately. No real-footage calibration was performed.

## Cinematic benchmark design

Mapped the cinematic intelligence proposal to a local unattended benchmark in docs/CINEMATIC_BENCHMARK.md. The historical study retained the original on all eight clips. The proposed recovery controls test whether the selector can recognize a known improvement. No new runner, models or human judgments were added. Full verification passed with SDK 26.5 including 62 validator tests.

## Phases 9 and 10 · Automated grading benchmark

Documented the Phase 9–15 roadmap and implemented the study scorer and synthetic challenge runner. Replayed eight saved DJI study records without touching footage or votes. Verified fresh and resumed outputs and synthetic-only execution. The selector chose five of nine supplied inverse corrections and abstained on four. The optimizer reduced error in seven. Detectors matched 24 of 33 injected cues, with no temporal alarms on ten controls. See TEST_REPORT.md for the tint and blur limitations. No new dependencies or models. Full verification with SDK 26.5 passed including 64 validator tests.

## Phase 11 motion and Phase 12–13 adapters

Added matched-edit cinematic comparisons, timestamp partitions, cut-aware measurements, and sequential local VADB and Qwen workers. Fixed a missing verified-LUT catalog lookup found by the D-Log identity run. Two 4K identity checks, a generated VADB tensor test, mocked Qwen tests and full verification passed. Trained models remain pending installation approval. No user media or model weights are tracked.

## Phase 13 trained Qwen 4B smoke test

Linked the installed 4-bit 4B checkpoint and existing project MLX environment using ignored local symlinks. Ran two offline synthetic comparisons in both presentation orders. The original won against the washed-out variant, and identical inputs tied. No new weights downloaded. Real-scene calibration remains open.

## Optional model installers and Phase 12 trained inference

Added explicit Qwen and VADB setup commands to the validator skill and README. Verified the installed 4B checkpoint, downloaded the authorized VADB weights and tested both judges offline. The identical-input and degraded-input controls passed. No weights, local environments or reports are committed. See TEST_REPORT.md for limitations.

## Offline verification prerequisite

Quoted the clip-advisor description so skill metadata passes YAML validation. Disabled YuNet fetching during synthetic clip-advisor tests. All 41 clip-advisor tests passed offline. Normal interactive behavior is unchanged.

## Phase 14 and 15

Added session-aware VADB and Qwen paired comparisons, a checksum-locked optional calibration experiment, and confidence intervals against retaining the original and the individual judges. Added deterministic feedback controls, saved decision audits and stricter runtime checks on gains, sample separation and retries. Updated both skills and the README. Full verification and 75 standalone validator tests passed. Human calibration is pending. No new dependencies, model downloads, automatic approvals or changes to optimizer weights.

## Professional grade review walkthrough

Added a README workflow covering matched Resolve renders, judge coverage, independent preferences, retry audits and matched-master delivery checks. Verified the command flow using synthetic Rec.709 footage, a saved two-judge report and a previous DJI decision. Both the synthetic grade and the DJI report passed the audit while retaining HUMAN_REVIEW_REQUIRED. No new models or media were added.
