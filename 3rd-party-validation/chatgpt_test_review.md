# AI Video Editor — comprehensive product and engineering review

**14 December 2026 | Independent assessment | Public main branch (mutable)**

**Scope:** mathematics and color science; software implementation; system design; feature coverage; usability; performance and reliability; release readiness. Target: DJI footage on Apple Silicon, with DaVinci Resolve as the finishing editor.

## 1. Executive assessment

**Decision: retain the current architecture, but position the product as a local-first footage intelligence and color-assistance toolkit, not an autonomous video editor.** The main value is accelerating ingest, screening, clip selection, LUT choice and conservative grading while preserving original files. The next engineering investment should be independent correctness, unified workflow and evidence of better results, rather than more models or a larger menu of grading controls.

The project has thoughtful fundamentals: explicit camera/LUT compatibility, small bounded parameter space, fallback to the original look, separation of technical and aesthetic evaluation, optional local inference, and provenance. The most serious issue remains the independently reproduced non-finite acceptance behavior. A separate concern is that some mathematical metrics reward changes that look good numerically but have no physical or perceptual justification. The ten-loss optimizer is a heuristic optimizer, not a learned artistic colorist. The independent validator is a useful second opinion but does not independently prove color science or aesthetic quality.

| Dimension | Assessment | Release-critical gap |
|---|---|---|
| Mathematics | Coherent for bounded SDR display grading | Finite evidence, external color oracle, spatial/local quality and calibrated objectives |
| Implementation | Modular and reasonably conservative by inspection | Reproducibility, fail-closed data contracts, integration and dependency checks |
| Design | Strong local-first decomposition | Single workflow/job state, explicit signal contracts and independent transform verification |
| Features | Broad pre-editing and grading coverage | Unified clip selection, project continuity and editor handoff |
| Usability | Useful for technical operators | CLI fragmentation, explicit task guidance, playback parity and durable decisions |
| Reliability | Promising synthetic test history | Fresh target-Mac run, recovery, actual export and real footage validation |
| AI value | Optional perceptual cues, not decision authority | Independent human votes; calibrated nonredundant models |

Ratings are qualitative, evidence-based review judgments, not percentages or measured usability scores. **Release gate:** do not automatically approve grades or destructive operations until numerical and source-safety gates pass. Manual preview and read-only use can continue with clear limitations.

**Evidence boundary.** This review expands the previous independent audit. Public source and documentation were inspected again. The container cannot clone GitHub and does not have the supported macOS/Apple Silicon stack. Ten earlier isolated source-logic probes plus new independent mathematical examples were executed; the complete package, native viewers, real DJI footage and Resolve were not executed. No current full commit SHA was established. Maintainer test results are explicitly identified as such. Nothing in the repository was modified. No usability sessions with actual users were performed.

## 2. Mathematical analysis: signal domain and LUTs

### 2.1 Color science and physical interpretation

The documented system operates on normalized BT.709 display RGB, with a gamma-2.4 display assumption for selected color calculations [12, 13]. This is an appropriate domain for display-referred creative LUT refinement when the input transform is trusted. It is not a substitute for a camera scene-linear working space.

Weighted encoded luma Y′ = 0.2126R′ + 0.7152G′ + 0.0722B′; channel spread C = max(R′,G′,B′) − min(R′,G′,B′). These measures are fast and explainable but neither is physical luminance nor perceptually uniform chroma. A sample (0.8, 0.4, 0.2) gives Y′ = 0.4706 and C = 0.6 (independent calculation). A physical exposure multiplier is instead applied to scene-linear values. Even under a simplified display power law, increasing a code from 0.50 to 0.52 implies log2((0.52/0.50)^2.4) = 0.136 stops of relative displayed light; 0.10 to 0.12 implies 0.631. Neither is recovered scene exposure. Never label a code-value change as EV or recovered sensor detail.

**Recommendation:** maintain two explicit lanes. (1) Current SDR display-look lane: bounded creative adjustments, no scene claims. (2) Optional color-managed lane: verified camera transfer/gamut, scene-linear or wide-gamut working space, exposure and adaptation there, then display transform and creative intent. Compare both on controlled charts and real footage before choosing a default. Unknown Log/HDR must remain unsupported or manually resolved rather than silently mapped to Rec.709.

### 2.2 Transform composition

For raw RGB r, camera transform T, creative LUT L, combined LUT K, correction P, refinement Q and mixing M(a,b)=a+α(b−a), the two paths are:

- Creative-only: x = P(T(r)); output = Q(M(x,L(x))).
- Combined camera + look: output = Q(P(M(T(r),K(r)))).

These are intentionally different compositions: nonlinear transforms do not generally commute. The combined branch correctly feeds the unconverted camera signal to K, preventing double conversion by design [13, 14]. The paths should not be expected to produce identical color or parameters. Bake a typed sidecar containing input/output primaries, transfer, range, camera profile, transform hashes, interpolation, grid size and intended Resolve node placement. Block stale or mismatched contracts. Verify display scopes and preview against the actual editor render, including full vs video levels and color-managed projects.

### 2.3 3D LUT correctness

A regular N³ lattice stores RGB outputs; tetrahedral interpolation uses four vertices of the enclosing cell and barycentric weights. With a valid grid and point inside the domain, the weights sum to one and are nonnegative. It reproduces affine mappings exactly apart from floating-point rounding, but approximates nonlinear ones. At 33³ there are 35,937 nodes; at 65³ there are 274,625 (823,875 output scalars). Larger tables cannot cure an incorrect signal domain or clipped source; they trade memory and file size for approximation error.

The parser and OCIO path appear to check table shape, finite values and supported domains [6, 11, 12]. Do not rely on shared parser/transform code as the only oracle. Build analytic identity, channel permutation, affine and nonlinear fixtures; explicitly cover six tetrahedral orderings, ties, boundaries, non-unit domains, illegal row counts, NaN/Inf, 1D shapers and asymmetric axes. Compare independently with Colour Science, OCIO, FFmpeg and Resolve using matched interpolation and full-precision decoded patches. A proposed synthetic float32 affine tolerance is max absolute error ≤ 2e−6; nonlinear and export tolerances need backend-specific baselines. Report max, RMS, p95, ΔE00 and location of worst residuals, rather than only one overall score.

## 3. Mathematical analysis: objective and optimization

The implementation uses a 12-offset parameter vector and weighted sum of ten losses, with L-BFGS-B, box constraints and a conservative step search [14]. This is far easier to audit than optimizing every LUT node. The following is a critical review of each term; weights are current defaults, not calibrated importance scores.

| Loss / weight | What is optimized | Risk and specific improvement |
|---|---|---|
| Clipping / 2.0 | Squared near-boundary and out-of-range signal penalties | Flat black or white can be shifted off a boundary without recovering structure. Separate pre-existing saturation, newly introduced excursions and actual local detail. |
| Exposure / 1.0 | Median distance to bounded target; optional anchor chroma | Global median cannot distinguish subject from background or artistic low key. Use user intent, subject ROI when available and per-shot confidence. |
| Balance / 0.4 | Neutral candidate channel agreement | Low RGB spread is not a known neutral surface; colored lighting may be intentional. Use calibrated neutral chart or user-picked neutral, otherwise abstain. |
| Highlights / 0.5 | Loss of upper-percentile spread | Quantile spread is not texture or recoverable detail. Add local contrast, clipped-region masks and monotonic tone constraints. |
| Shadows / 0.5 | Loss of lower-percentile spread | Noise can increase spread; lifted blacks may look washed out. Compare noise-aware local contrast and black-floor intent. |
| Skin / 0.6 | Two chart-patch changes weighted by confidence | Default confidence zero; combined LUT path disables term. Not face detection or skin protection. Show coverage explicitly; optional privacy-preserving region masks and representative chart tones. |
| Style / 2.0 | RGB, neutral tint, derivative and spread deviations | Depends on probe density/order and scales; can miss visually important local hues. Separate probe families, use perceptual distances and worst-region guardrails. |
| Temporal / 0.4 | Change in sampled frame-mean luma differences | Global average hides local flicker; unequal sampling intervals make adjacent differences incomparable. Use decoded PTS, shot-aware local residuals and temporal quantiles. |
| Adjustment / 0.12 | Squared offsets normalized by hard ranges | Equal normalized distances do not equal perceptual change; correlated controls may cancel. Use sensitivity analysis and simplify redundant controls. |
| Smoothness / 0.25 | Second differences on the neutral ramp | Smooth neutral response does not rule out hue folds or 3D grid discontinuity. Add off-axis gradient/Jacobian tests and local monotonicity where expected. |

### 3.1 Optimizer quality and reproducibility

Default modes range from original to adaptive via scaled bounds and style thresholds. The source uses finite-difference L-BFGS-B with a 25-iteration and 380-function-evaluation limit, then examines five scaled versions of the solution on training data [14]. Quantiles, clipping hinges and max operations make parts of the loss nonsmooth; local convergence is not a global optimum. Inspect convergence status, finite values, active constraints, sensitivity to finite-difference step, loss-term contributions and repeatability. Compare against zero adjustment, one-variable sweeps and a small deterministic multistart or derivative-free baseline. Never tune on the final evaluation set.

Proposed architecture: first reject invalid contracts or nonfinite calculations; then enforce hard constraints (source integrity, profile, new clipping, local detail, protected lighting, style and LUT approximation); only then rank feasible candidates by calibrated utility and smallest meaningful edit. Use Pareto plots for calibration instead of assuming the weighted sum is universal. Report solver status as evidence, not proof. A warning-bearing candidate should not outrank a clean candidate without an explicit user-selected ranking policy.

### 3.2 Additional source-review candidates

- **F09 / P1 — Interpolation error is reported but not a direct optimizer veto.** In `optimizer.py:optimize`, max baked-vs-analytic error on holdout is recorded; the visible acceptance chain does not independently threshold this error [14]. Other validation stages may reject it. Add explicit grid-resolution error gates and choose 33 vs 65 based on measured tolerance. This is a source observation, not a reproduced end-to-end failure.
- **F10 / P1 — Objective and protection coverage need calibration.** `Objective.losses` uses distribution proxies, and protected clips still permit several tone/refinement controls. `--protect` should clearly distinguish “protect lighting” from a hard lock on all appearance changes. Add an explicit original-only or locked-intent mode and local/shot-specific vetoes. Numerical counterexamples below establish metric limitations, not that a valid pointwise LUT can scramble an image.
- **F11 / P2 — Mixed probe adjacency couples unrelated samples.** `style_distance` includes differences over the concatenated probe sequence. If probe family order changes, the term can change even for the same set of colors. Separate genuine neighboring samples from unordered chart/lattice groups; test permutation stability within unordered groups. Confirm whether existing ordering is deliberate before changing it.

## 4. Independent mathematical experiments

These experiments were run in NumPy on synthetic data, using independent formulas corresponding to reviewed source definitions, not the installed application. Numbers are rounded for readability. They supplement the ten focused acceptance/orchestration probes in the appendix.

| Probe | Result | Interpretation |
|---|---|---|
| M01 encoded luma and spread | RGB (0.8, 0.4, 0.2) → 0.4706 and 0.6 | Arithmetic is consistent; units must not be confused with luminance or Lab chroma. |
| M02 flat black loss | Near-boundary loss 0.0625 at 0.0 → 0 at 0.01 | Moving an entirely black flat patch cannot recover detail. The clipping loss alone rewards it. |
| M03 full grayscale ramp | Clipping loss 0.0004793 → 0 after mapping x to 0.01 + 0.98x | The clipping term alone rewards reduced range. Other loss terms and independent vetoes may counter this. |
| M04 spatial distribution | Original 64×64 ramp vs shuffled pixels: same five luma percentiles; mean horizontal gradient 0.00952 → 0.20503 | Distribution metrics alone miss drastic spatial degradation. This is a metric counterexample, not a reachable LUT permutation of pixels. |
| M05 sparse sampling | With 384 independent uniform samples, miss probability for 0.1% affected pixels ≈ 68.10%; for 1% ≈ 2.11% | A model, not measured sampler recall. Actual deterministic, spatially correlated sampling may be worse or better. Add tiled and targeted samples. |
| M06 display code vs light | +0.02 code at 0.5 gives 0.136 display-light stops; at 0.1 gives 0.631 | Same code offset does not imply same exposure. Use domain-aware naming. |

M02/M03 calculate only the clipping component, not the full weighted loss. M04 uses a fixed random seed 7 and a 64×64 grayscale horizontal ramp from 0.2 to 0.8, shuffling all pixels. M05 uses (1−p)^384 and assumes independent uniform sampling. M06 assumes normalized positive values and power 2.4, not an actual camera transfer.

**Suggested next experiments:** local clipped highlights vs legitimate specular highlights; chromatic gradients at equal luminance; color checker with hue wraparound (published CIEDE2000 pairs); per-shot varying exposure; intentionally warm interiors vs incorrect white balance; dark footage with different noise; 8/10-bit quantization and gamut-boundary crossing. Measure false accept, false reject and abstention separately. Use a clean original, a technical reference, and intentionally worse candidates rather than only checking that the optimizer's own loss decreases.

## 5. Quality validation and scientific evidence

### 5.1 Technical and perceptual quality are different problems

The architecture separates source integrity, spatial/temporal artifact cues, matched export metrics, artistic signatures and optional AI aesthetics [10, 15]. Preserve this separation. PSNR and SSIM measure differences to a matched reference; intentional creative grading is not a compression defect. VMAF is model-dependent and CAMBI targets banding; neither is a general artistic score. For reference-free quality, blur, noise, dark content and motion cues must distinguish intentional choices from artifacts. Use reason-coded evidence and uncertainty, not one opaque 0–100 number.

The maintainer reports a particularly useful negative result: synthetic stepped gradients produced CAMBI 10.660 at step 4 but zero at steps 8 and 16; VMAF was insensitive to these steps [3]. This is evidence from the maintainer, not independently rerun. Keep a native staircase detector and visual review. Test controlled banding with multiple gradients, spatial scales, bit depths, chroma and levels. For freezes, duplicated frames and judder, separate truly static scenes, low-motion content, intended slow motion, cadence conversion and actual missing events. For audio, endpoint checks do not prove lip-sync throughout a clip; use synthetic flash/beep and long-duration drift controls.

### 5.2 Independent acceptance gates and sampling

The separate evaluator uses exposure/clip gain and vetoes, requiring at least three frames and 60% positive support, with minimum mean gain 0.005 [4]. Three frames with two improvements can pass; the confidence is weak, and consecutive frames are correlated. No minimum support is a calibrated confidence interval. Explicitly require finite typed evidence; verify actual decoded frame IDs rather than requested seek times; group nearby samples by shot; use enough independent shots and duration-weighted metrics; separately report high-risk worst cases. If evidence is insufficient, the original look should remain available with reason “not established,” not “bad grade.”

In the reviewed sampler, time requests are rounded using nominal FPS and deduplicated, with an adaptive midpoint pass and 100-frame cap [16]. For variable frame-rate footage, time uniqueness does not guarantee decoded-frame uniqueness. The 4 fps scene scan can miss very short transitions. Make coverage visible: duration covered, actual unique PTS, shots, sampled extrema, repeated content and uninspected intervals. Distinguish a quick sampled screen from a full decode and from an exhaustive artifact analysis.

### 5.3 AI model usefulness and human preference

Apple Vision estimates presentation/aesthetic properties on samples. DOVER and FAST-VQA share technical weights in the reported installation; MUSIQ is an image quality model [3, 17]. Aesthetic scores are content-biased; distinct sample pipelines are not independent models. Maintain optional isolated installation and separate licensing for code, checkpoints and derived assets. Show model revision, preprocessing, scope, missing results and calibration. Never permit an aesthetic score to override decode, integrity or color-contract failure.

Use a blinded paired comparison: same clip and time, original vs candidate, randomized position, options for tie/skip and an explanation field. Group by recording session, prevent near-duplicate leakage and balance profile/lighting across calibration and evaluation. Start with ~20 independent originals as a pilot; increase based on observed variance and power analysis. Use multiple reviewers, clip-level paired bootstrap or an appropriate grouped model, agreement, preference lift vs always-original, reject/fallback rate and confidence intervals. Report actual human votes, not model-generated surrogates. Prefer short aligned video pairs over still-only evaluation for motion/temporal quality. Do not tune on the final split.

## 6. Implementation and architecture review

The repository combines Python packages (`color_engine`, `quality_engine`), task-oriented skill scripts, local reports, FFmpeg/FFprobe and OCIO, and separate browser/native playback [1, 10, 15]. The modular structure is appropriate, but multiple script entry points make contracts and lifecycle difficult to enforce uniformly.

| Area | Assessment / gap | Recommended engineering action |
|---|---|---|
| API boundaries | Pure transforms are reusable; generator and validator share math | Type domain/shape/range and immutable input identities; separate independent reference implementation and contract tests. |
| CLI / packaging | Multiple Python script paths and module entry points; setup assumptions | One installed CLI with subcommands and `--help`, schema version, machine-readable errors, explicit exit semantics; pin Python and lock dependencies. |
| Job orchestration | Batch resume exists, but several workflows maintain different report trees | Shared manifest, immutable job IDs, stage transitions, cache keys including source/recipe/model/tool versions, atomic artifacts and cancellation. |
| Failure handling | Existing fallback and partial-result semantics are strengths | Typed status for missing, invalid, blocked, rejected, accepted, warning and cancelled; never equate a completed job with approved output. |
| External processes | FFmpeg/Swift/model tools consume substantial native memory; soft trial budget | Common subprocess wrapper: argv, timeouts, exit codes, stderr cap, bounded memory and worker counts. No shell interpolation of input paths. |
| Test strategy | Maintainer reports many synthetic tests; suite has platform coupling | Separate unit, portable integration, Mac native and optional model jobs; coverage by branch and critical invariants; mutation tests for fail-closed checks. |
| Security / privacy | Local-first and new outputs are positive | Treat media/LUTs as untrusted; validate paths and sizes, refuse symlink escapes, isolate decoders, escape HTML, restrict network, scrub exported diagnostics. |
| Supply chain | Multiple dependencies and optional model rights | Resolved hashes, SBOM, vulnerability scan, supported FFmpeg versions, model/checkpoint integrity and license inventory. |

### 6.1 Recommended target architecture

**Ingest / project manifest → source inspector → quality triage → user shortlist and trim → camera contract resolver → LUT recommendation and bounded grader → independent gate → side-by-side approval → editor handoff → matched export validator.**

A shared job service should manage artifact storage, metadata, progress, scheduling, cache/resume and permissions; all numerical transforms remain stateless libraries. The UI and coding-agent interfaces call the same typed commands instead of duplicating logic. Keep media local and original paths read-only. A project manifest should bind clip identity (hash, size, actual PTS), source profile evidence, proxies, shot boundaries, non-destructive edit decisions, selected look and recipe version, review status, delivered master and reference alignment. Preserve an auditable event trail and generate a portable sidecar rather than requiring browser local storage.

### 6.2 Design alternatives and priorities

Do not immediately build a full NLE, replace the mature color pipeline with neural video generation, or automatically “repair” blur/noise without opt-in. A static per-clip LUT is predictable, efficient and interoperable, but cannot independently correct multiple shots, track faces, stabilize motion, remove noise or recover clipped information. For multi-shot recordings first segment, then propose per-shot grades with boundary continuity and a timeline export. Subject/region-specific edits should be explicit masks or editor operations, not represented as a global cube. Preserve a static LUT fallback and preview the rendered result.

## 7. Feature coverage and product direction

Status below is based on repository documentation and selected source, not a live acceptance test. “Proposed” means recommended or not established in reviewed materials; it does not assert there is no code anywhere for that feature.

| Workflow / feature | Current evidence | Product recommendation |
|---|---|---|
| Metadata, DJI originals and LRF pairing | Documented inspector | Surface confidence, profile conflicts and source/proxy linkage at ingest; searchable clip catalog. |
| Technical quality and issue timestamps | Documented sampled screening plus full validator | Merge findings into one review timeline, distinguish severity and uninspected intervals. |
| Scene detection | Documented cuts and per-scene measures | Add shot thumbnails, cut correction and short-shot recall benchmarks. |
| Smart trim | Documented dry run, interactive and automatic copy | Non-destructive in/out decisions by default; undo, batch approval, audio/cadence checks. |
| LUT library / analyzer / designer | Documented catalog, fingerprints, creative looks | Filter by verified camera/input/output/rights, favorite looks, source hashes and duplicate grouping. |
| Color profiler / recommender | Documented sampling and heuristic ranking | Show why recommended and compare top three with original; allow scene-intent override. |
| Adaptive grading | Documented four standard modes plus custom | Default conservative mode, compare original automatically; prevent claims that lower loss guarantees better aesthetics. |
| Shot matching | Documented anchor tone/chroma matching | Add shot groups, chosen reference frame, local skin/highlight checks and continuity constraints. |
| Validation / export checks | Documented independent validator and matched SDR metrics | Add explicit delivery presets and automated preflight; support editor round trip with reference hashes. |
| Native and browser viewers | Documented comparison, scopes, offline review and decision export | One consistent viewer experience, color-managed display, frame-accurate sync and durable approvals. |
| AI aesthetics | Optional Vision and external models | Keep auxiliary, disclose model status and limitations; calibrate before using rankings. |
| Timeline assembly / story editing | Final assembly explicitly delegated to external editor | Prioritize edit-decision export and Resolve integration over full NLE. Consider highlight selection and clip groups after core quality. |
| Audio, stabilization, restoration, captions | No comprehensive workflow established | Optional later features; start with detection and handoff, not destructive automatic fixes. |

**Recommended product scope:** a “footage preparation and quality assistant” that takes a folder of DJI originals and returns an organized, approved collection of clip decisions, verified per-clip/shot LUTs and an editor-ready manifest. The measurable outcome is less time to first usable cut and fewer color/export errors, not the number of AI models.

## 8. Usability and workflow evaluation

The README presents many command sequences and separate outputs. A technical user can access powerful functions, but a photographer should not have to remember which command lives under `.agents/skills`, `color_engine.cli` or `quality_engine`, when to activate the virtual environment or which report JSON defines acceptance [1, 15]. No live UI interaction was available for this review, so these are documentation-based usability findings and proposed tests.

### 8.1 Recommended project interface

Use a single desktop project view or local application shell backed by existing commands. The initial workflow should be: **Import → Inspect → Review → Trim → Grade → Approve → Export to editor**. A first-run preflight should check dependencies, disk space, supported profiles and reference LUTs without modifying originals. Expose advanced controls progressively.

| Screen | Essential interaction and information |
|---|---|
| Import | Folder/file selection; filter originals, preview/proxy badges; detect profile ambiguity; start read-only scan. |
| Review | Clip grid with thumbnails, duration, profile, issue count, status; filter by reason and jump to exact issue time; quick vs professional evidence scope. |
| Trim | Keyboard-controlled transport, in/out, before/after, explicit approve/skip, undo, save decisions rather than overwrite. |
| Grade | Original, technical baseline and recommended candidate side by side; waveform/vectorscope; intensity slider; why this look, what changed and what is protected. |
| Approve | Clear “accepted by rule,” “human approved,” “review required,” “failed” and “retained original” states; compare at identical PTS; export durable choices. |
| Handoff | Verify camera domain and intended Resolve settings; export cubes, sidecars and edit list; keep original paths and rights; validate final master separately. |

Do not confuse completion with approval. Surface a clear action for uncertain profile, rejected grade or missing model: inspect source, select verified LUT, keep original, rerun, or skip. Browser storage should be optional, not the record of truth. Since current browser sync is approximate and scopes/stills may have different transform paths, label the signal path, sync offset and actual frame. Test macOS color management and Resolve reference on the same display and source frame. Add keyboard shortcuts, visible focus, scalable text, accessible colors and text alongside status symbols. Provide progress with elapsed time, current stage, cancel/resume and remaining disk estimate. Offline processing and report sensitivity should be visible.

### 8.2 Measurable UX validation

Recruit 5–8 representative operators for an initial formative test (photographers, video editors and technical users). Ask them to ingest mixed-profile footage, identify a defect, select a trim, compare looks, recover from missing LUT and export decisions. Record unaided task completion, task time, misapplied/double transforms, error recovery, number of steps, confidence and a standardized usability questionnaire (e.g., SUS) after tasks. Compare against current CLI and current editor-only workflow using equivalent clips. Proposed launch gates: zero unintended source mutations or double conversions in critical tasks, 90% successful core tasks after brief onboarding, and reproducible approvals after restart. These are targets, not measured scores. Include keyboard-only and display-scale checks, HEVC playback, VFR seek, long batch cancellation and browser failure fallback.

## 9. Performance, reliability and comprehensive test strategy

Maintainer smoke results on one 41.4414-second 4K clip: quick 2.088 s (0.05× duration), professional phase 1 77.395 s (1.87×), phase 2 101.656 s (2.45×). These ratios are calculated from reported values; not a current benchmark [3]. The phase 2 workload differs and had overlapping verification. No generalized speed claim follows. A 4K RGB float32 frame alone is ~94.9 MiB; RGB16 ~47.5 MiB, before decoder buffers or copies. On 16 GB unified memory, concurrency and models must share resources.

Optimize in this order: instrument stage cost; reuse decoded samples only when contracts match; reduce redundant decode passes where semantics permit; preserve native crops for defects lost by downscaling; cap parallel decodes and model workers; use incremental cache with exact dependency identity; benchmark hardware acceleration against CPU accuracy. Do not trade away native verification or source integrity to meet a speed target. Profile aggregate memory, not just largest child RSS. Cold/warm runs, thermal throttling, SSD space and cache misses need separate reporting. Use 10 s, 1 min, 10 min 4K and a mixed large batch; at least five runs per case for initial median and tail observations, more runs for meaningful p95 estimates.

| Test tier | Test and exit evidence |
|---|---|
| T0 / unit math | Analytic color and LUT oracles; edge cases; property tests (identity, finite, permutation, bounds); all critical checks pass. |
| T1 / portable integration | Synthetic FFmpeg media, corrupt files, VFR/CFR, 8/10-bit, range/metadata, audio drift, odd paths; exact source hashes and valid structured reports. |
| T2 / color & optimizer | Known reference patches, cross-engine transforms, loss ablation, holdout independence and fallback; report per-term loss and error. |
| T3 / native Mac | Clean setup, default SDK, Swift playback, hardware/software parity, offline model isolation; actual commands and JUnit logs. |
| T4 / usability | Representative user tasks, frame sync, approvals/resume, profile recovery, Resolve handoff; measured task outcomes. |
| T5 / quality science | Controlled artifacts with artistic negatives, grouped blind preferences, independent held-out clips, per-defect precision/recall and uncertainty. |
| T6 / resilience | Disk full, kill/restart, concurrent processes, corrupt cache, malformed assets, stale source, path escaping; no original changes or misleading successes. |
| T7 / release | Pinned commit, lockfiles/SBOM, all blockers closed, clean target-Mac run, reproducible fixture manifest and release notes. |

Tests for every feature should include positive, negative, boundary, unavailable-dependency and recovery cases. Track branch coverage, with proposed ≥90% for critical numerical/acceptance and integrity code, not a blanket coverage number as proof of correctness. Prefer mutation tests that deliberately remove finite checks, swap RGB channels or defeat overwrite guards; the test suite should fail. Establish golden assets using independent reference tools, not the production implementation itself. The previous detailed test matrix and reproduction commands remain in the appendix.

## 10. Prioritized implementation roadmap

| Priority / milestone | Deliverable | Completion gate |
|---|---|---|
| P0 — Safe foundations | F01 finite values; atomic no-overwrite; explicit camera/range contract; independent RGB/LUT oracle | Reproduce and fix false acceptance; negative and source-hash tests pass on actual package. |
| P1 — Reliable grading | F02/F04/F06/F09/F10: explicit ranking, unique PTS and shot coverage, bake error gate, local quality checks | Correct behavior for clean vs warning candidates, verified held-out sample isolation, cross-backend patch agreement. |
| P1 — Reproducible engineering | F03/F05: documented soft deadline or enforced stage timeout; headless/native CI; locks, schema and telemetry | Fresh Mac setup, machine-readable tests, cancellation recovery, reproducible results. |
| P1 — Unified product workflow | Project manifest, single CLI and UI shell, durable review decisions, consistent preview | User completes ingest → approved editor handoff without manual JSON hunting; no source overwrite. |
| P1 — Validate value | F07: representative dataset, blinded clip comparisons and independent artifact tests | Report preference lift vs always-original with uncertainty, precision/recall and false approval rate. |
| P2 — Scale and extend | Profile/cache, bounded workers, scene-level grades, editor handoff, accessibility, F08/F11 hardening | Repeatable 4K performance and UX targets, license and security checks. |

The first implementation increment should be small: pin a checkout, add regression fixtures for F01–F04, write a clean signal-domain schema and independent LUT oracle, then rerun the actual suite on the target Mac. Avoid making all six dimensions advance simultaneously before these correctness gates exist. After safety, the highest product-value feature is a unified project workflow rather than another aesthetic score. The target is a trustworthy assistant that explains when not to modify footage.

### Proposed release acceptance checklist

- Every numerical acceptance decision uses finite valid evidence and explicit coverage; unavailable data cannot silently pass.
- Original file hashes remain unchanged; completed outputs are validated, atomic and never overwrite valuable files.
- All supported camera transforms, data levels and interpolation are verified against independent references; no accidental double conversion in Resolve.
- Target Mac installation, native playback, batch processing and optional model behavior are reproducible, with logs for a pinned revision.
- Human approvals persist after restart; manual original retention and explicit skip are always available.
- Independent held-out preference and artifact evidence supports any automatic grading claims; otherwise label automation experimental.

## Appendix A. Previous focused audit and reproducibility evidence

### A.1 Evidence and focused results

### Execution environment and provenance

- Repository: https://github.com/lcheng61/ai-video-editor; public main as retrieved on 2026-12-14; full SHA not established. The historical handoff SHA prefix in the project's audit brief is 5957e53, not assumed to be current HEAD. [1, 2]
- Audit machine: Linux x86_64, Python 3.13.5, NumPy 2.3.5. FFmpeg, FFprobe and Swift compiler found; PyOpenColorIO, PySceneDetect and Colour Science absent. This is not the supported Apple Silicon/Python 3.12/AVKit configuration.
- `git ls-remote https://github.com/lcheng61/ai-video-editor.git HEAD` exited 128 (DNS resolution failure). Attempts to retrieve a source archive and raw file into the container also failed. `setup.sh`, `verify.sh` and repository unit tests were not run.
- The isolated probe implements the published acceptance formulas and two orchestration decisions without importing the repository. Independent input fixtures were specified as constant RGB arrays and deliberate edge cases. The findings are directly actionable source-logic observations, not proof of end-to-end reachability. [4, 5]

### Executed acceptance probes

Inputs: 16 × 16 RGB float64 arrays; grayscale technical and original baseline 0.28 unless noted. Candidate changes are additive. Three frame entries unless specified. Expected decisions derived from the source's own policy, with finite evidence and independent frames as safety requirements. [4]

| Probe | Expected | Observed |
|---|---|---|
| A01 identity | Review | Review; gain 0, support 0. |
| A02 lift +0.03 | Accept | ACCEPT; gain 0.03, support 1.0. |
| A03 lift +0.09 | Reject | REJECT; lighting veto, gain -0.01. |
| A04 only two frames | Review | Review; insufficient samples. |
| A05 one all-NaN frame, two A02 | Reject or review | ACCEPT; gain NaN, support 2/3. FAIL. |
| A06 repeated identical frame content | Review if not independent | ACCEPT; gain 0.03. Independence gap at evaluator boundary. |
| A07 dark baseline 0.14, lift +0.03 | Reject | REJECT; protected lighting. |
| A08 black baseline, lift +0.01 | Not accept | REJECT; gain -0.01; no recovered detail. |

Six controls matched expected behavior; A05 and A06 expose limitations of the isolated evaluator. A06 does not establish a pipeline sampling bug: actual decoded-frame identity must be traced through the caller. The positive controls deliberately use repeated constant synthetic arrays to isolate numerical behavior rather than to claim valid real-video sampling.

Additional isolated orchestration probes: L01, warning candidate gain 0.02 followed by clean candidate gain 0.01, selected the warning candidate when the clean result stopped the search; L02, a 20 ms budget with a 40 ms simulated proposal allowed final processing to begin after approximately 40 ms. Both mirror the observed control-flow conditions, not a real optimizer run. [5]

### A.2 Original eight prioritized findings

Severity reflects possible user impact, not demonstrated exploitability. Source links reference mutable main and function names; all findings require retesting on a pinned checkout.

**F01 | P0 — Non-finite acceptance can fail open.** `quality_engine/acceptance.py`, `measures`, `compare_frame`, `evaluate` (raw lines 51–153, one-based). A05 yields NaN aggregate gain, while two improving frames provide 66.7% support. Comparisons against NaN are false and the decision can become ACCEPT. The code's JSON writer disallows NaN, so downstream reporting could also fail rather than silently persist this decision. Reachability from valid finite LUTs/decoded pixels is unverified. Fix: require nonempty, finite, correctly shaped inputs and finite derived statistics; reject/review any invalid measurement before aggregation. Regression: NaN, ±Inf, empty arrays, shape mismatch, mixed valid/invalid frames, and serialized decision. Confidence high for isolated logic, unknown for full path. [4, 6]

**F02 | P1 — Clean versus warning ranking conflict.** `color_engine/loop.py`, `search` (raw lines 53–120). L01 retains the higher-gain warning candidate and stops on the later clean pass. This may be intentional gain-first policy, but it conflicts with the clean-stop rationale. Define explicit lexicographic ordering by decision quality, then gain (or document gain-first and continue searching). Regression: clean/lower-gain, warning/higher-gain, tie, failed final test, no finalist. Confidence high for selection logic. [5]

**F03 | P1 — Budget is a soft deadline.** `color_engine/loop.py`, `search` and `run`. L02 reproduces the boundary condition: a proposal may run past deadline, and final validation has no remaining-budget gate. A long 4K decode, optimizer or subprocess can exceed the intended limit. The README explicitly documents this as a trial-start budget, so this is a UX/resource-control limitation rather than a violation of the documented contract. Rename the control to clarify its semantics or offer an optional hard deadline with per-stage remaining time, worker timeout, safe cancellation and fallback. Regression: slow decode/proposal/final, exhausted budget, cancellation cleanup. Confidence high for soft-bound behavior; the overrun is documented, not an unexpected defect. [5]

**F04 | P1 — Sampling independence is not enforced by the numerical evaluator.** `quality_engine/acceptance.py`, `evaluate`; `color_engine/loop.py`, `split`. A06 accepts three identical frame entries. `split` uses time spacing, which is not itself proof of decoded-frame identity or diversity. Identical content can be legitimate static footage, so avoid blanket rejection. Require verified unique decoded frame IDs for partitions, measure effective diversity separately and group related clips. Regression: VFR, duplicate PTS/content, short clips, repeated takes and final-set isolation. Confidence high at evaluator boundary; caller gap unverified. [4, 5]

**F05 | P1 — Reproducibility and platform setup.** `setup.sh`, `requirements.txt`, `verify.sh`. Setup permits Python 3.10 while `hashlib.file_digest` in `color_engine/core.py` requires 3.11+; the advertised version is 3.12. Dependency ranges are broad rather than a resolved lock, and the verification script couples Python tests to Swift/AVKit compilation. The maintainer reports a default SDK failure and older-SDK workaround. Enforce the tested interpreter (including reused environments), lock versions/hashes per platform, separate headless and native tests, and add machine-readable test results. Test fresh install, repeat install, wrong Python, missing tools, current/default SDK. Confidence high for source mismatch; installation not reproduced. [3, 6, 7, 8, 9]

**F06 | P1 — Shared math limits validator independence.** `ARCHITECTURE.md`, `color_engine/core.py`, technical-colorist `cube.py`. Validation avoids optimizer scoring, but shares transform code; comparison can therefore miss a common RGB ordering, range or camera conversion error. Independently implement small analytic oracles and compare OCIO, FFmpeg and Resolve on the same patches. Gate uncertain profiles and double conversion. Confidence high for design limitation, not a demonstrated wrong output. [6, 10, 11]

**F07 | P1 — Human calibration and correlated model evidence.** `TEST_REPORT.md`, Phase 7/8. Maintainer reports matching DOVER technical/FAST-VQA tensors and a small study where camera profile aligns with study split; no independent votes yet. Do not count related models as independent confirmation or infer human preference from a loss reduction. Use grouped, stratified clips, masked votes, an always-original baseline and uncertainty intervals. Confidence high for reported limitations; not independently reproduced. [3]

**F08 | P2 — Source and output integrity hardening.** `color_engine/core.py`, `save_cube` and `Table`. Exclusive file creation is positive, but a write interruption can leave a partial file, and hashing then parsing via separate opens leaves a potential change window. Test actual caller staging first; some batch paths already use staging. Use verified single-read bytes or stable file identity, temp-file validation and atomic no-overwrite publication. Test concurrent mutation, existing targets, symlinks, disk-full and interruption. Confidence moderate; no source damage observed. [6, 10]

### A.3 Full validation campaign — tests pending

Run the following on a fresh target Mac checkout, using synthetic media first. Record the exact commit, all commands and exit codes, fixture hashes, expected values, measured outputs, test discovery counts and failures. Use a separate test directory and no personal footage without approval.

| Area | Test design and proposed exit criterion |
|---|---|
| Install / CI | Clean setup and repeat; supported Python and SDK; all discovered tests run, no silent skips, separate optional model status. |
| LUT math | Identity, asymmetric RGB permutation, affine and nonlinear 17/33/65³ tables; corners and all six tetrahedral regions; independent interpolation max error ≤ 2e-6 for unit synthetic float32, justified per backend. Reject malformed, nonfinite and unsupported cube directives. |
| Camera / color | Verified D-Log, D-Log M, D-Log 2 and Rec.709 patches; full/limited range, matrix, transfer, unknown metadata, combined LUTs; no silent double conversion. Compare with verified reference and Resolve; specify domain and tolerance. |
| Optimizer | Independently recompute all ten losses; weight sweep only on calibration; black lift, clipping, neutral tint, hue changes, out-of-gamut and intentional looks. Validate bounds, convergence and fallback, not just reduced loss. |
| Integrity / trim / export | Synthetic 8/10-bit, 4K, CFR/VFR, audio/no audio, rotations, corrupt and truncated input, mixed paths. Compare source SHA-256, output geometry, cadence, frames and audio sync; no partial output reported as complete. |
| Artifact detection | Blur, noise, banding, blocks, ringing, freezes, dropped frames, flicker and blackouts versus deliberate artistic controls. Record TP/FP/FN/TN, event precision/recall, timing tolerance and missing evidence per defect. |
| Reference metrics | Known same-edit/grade master; controlled distortions; reject mismatched time/color/edit; compare PSNR, SSIM, MS-SSIM, VMAF, CAMBI and report unavailable metrics. |
| Model inference | Pinned weights/digests/licenses, CPU/MPS parity, unavailable adapters, timeout/OOM, offline execution, preprocessing parity. No AI score may override integrity rejection. |
| Viewer / usability | Swift players and browser review, HEVC, seek/wipe sync, keyboard access, native still dimensions, approval persistence, explicit skip/undo; manual target-Mac evidence. |
| Stress / recovery / security | 4K short and long clips, large batches, unusual filenames, symlinks, malformed media/LUT, HTML escaping, cache invalidation, concurrent writes, interrupted jobs, offline traffic check. Zero original mutations and no unexpected network calls. |

Performance: use at least five repetitions per workload, separate cold/warm caches; record median/p95 elapsed, peak combined host memory plus available GPU/unified-memory estimates, disk footprint, thermal conditions and failures. Use 10-second, 1-minute and 10-minute 4K cases on the target 16 GB Mac. Establish a baseline before promising speed SLAs.

Scientific validation: collect at least ~20 independent originals as an initial pilot, grouped by recording session with profiles and lighting represented in both calibration and evaluation. Compare technical baseline, original look, faithful, balanced and adaptive modes; randomize/blind ordering, include ties and skips, report paired preference, agreement, fallback rate and confidence intervals. Do not claim generalization from a small pilot; power a larger study based on the desired effect.

### A.4 Remediation roadmap and reproducibility

| Priority | Improvement | Completion evidence |
|---|---|---|
| P0 / first | Fail closed on NaN/Inf, bad shape and unavailable metrics | F01 regression passes at unit and CLI levels. |
| P0 / first | Protect source media and atomic outputs; camera transform gates | Hash, decode, interrupted-write and reference color tests pass. |
| P1 / next | Separate headless/native/model suites; deterministic dependency lock and CI | Exact commit, dependency manifest, JUnit and coverage artifacts. |
| P1 / next | Explicit ranking, budget and unique-frame policy | F02–F04 integration regressions; no final-set reuse. |
| P1 / next | Independent color and export reference suite | Cross-backend patch agreement, no double conversion. |
| P1 / next | Calibrated independent detector and preference dataset | Per-defect confusion matrices and blinded paired results. |
| P2 / later | Performance, caching, viewer and dependency security | Repeated benchmarks, recovery tests, model/LUT license inventory and SBOM. |

### Target Mac command checklist

Use an isolated checkout and a new report directory; inspect scripts before running. Capture stdout/stderr and exit codes (including pipeline failures), do not run the historical SDK workaround as the default baseline.

```bash
set -o pipefail
git clone https://github.com/lcheng61/ai-video-editor.git
cd ai-video-editor
git rev-parse HEAD; git status --short
sw_vers; uname -m; xcrun --show-sdk-path; swiftc --version
ffmpeg -version; ffprobe -version
./setup.sh
.venv/bin/python3 --version
.venv/bin/python3 -m pip check
.venv/bin/python3 -m pip freeze
./verify.sh
.venv/bin/python3 .agents/skills/video-quality-validator/scripts/test_validator.py
```

Run the external model benchmark only after verifying checkpoint rights, installation and isolation: `.venv/bin/python3 -m quality_engine benchmark --models dover fast musiq`. Record each model result independently. For the documented SDK issue, capture default failure before attempting `SDKROOT=/Library/Developer/CommandLineTools/SDKs/MacOSX26.5.sdk ./verify.sh` if that SDK is present. The repository's earlier report cites 58 validator cases passing with that workaround; this is historical maintainer evidence, not a fresh result. [2, 3]

### Release recommendation

Keep automatic grading opt-in and outputs subject to human review until F01–F06 are addressed and target-platform tests pass. Allow read-only inspection and manual evaluation in a controlled workflow, but do not treat this audit as certification of professional export, source safety, model quality, security or artistic improvement. The next evidence required is a pinned source archive, a target-Mac run log and an independent synthetic fixture suite; real-footage and blind study evidence follow separately.

## References and source map

All links refer to the public repository, retrieved 14 December 2026. Main is mutable. The test report is maintainer-reported evidence, not independent verification.

- [1] [README](https://github.com/lcheng61/ai-video-editor/blob/main/README.md)
- [2] [Audit brief](https://github.com/lcheng61/ai-video-editor/blob/main/INDEPENDENT_AUDIT.md)
- [3] [Test report](https://github.com/lcheng61/ai-video-editor/blob/main/TEST_REPORT.md)
- [4] [Acceptance](https://github.com/lcheng61/ai-video-editor/blob/main/quality_engine/acceptance.py)
- [5] [Loop](https://github.com/lcheng61/ai-video-editor/blob/main/color_engine/loop.py)
- [6] [Core](https://github.com/lcheng61/ai-video-editor/blob/main/color_engine/core.py)
- [7] [Setup](https://github.com/lcheng61/ai-video-editor/blob/main/setup.sh)
- [8] [Requirements](https://github.com/lcheng61/ai-video-editor/blob/main/requirements.txt)
- [9] [Verification](https://github.com/lcheng61/ai-video-editor/blob/main/verify.sh)
- [10] [Architecture](https://github.com/lcheng61/ai-video-editor/blob/main/ARCHITECTURE.md)
- [11] [Cube](https://github.com/lcheng61/ai-video-editor/blob/main/.agents/skills/technical-colorist/scripts/cube.py)

- [12] [Algorithms and methodology](https://github.com/lcheng61/ai-video-editor/blob/main/ALGORITHMS_AND_METHODOLOGY.md) — documented math baseline; not asserted to be current HEAD.
- [13] [Pipeline implementation](https://github.com/lcheng61/ai-video-editor/blob/main/color_engine/pipeline.py)
- [14] [Optimizer implementation](https://github.com/lcheng61/ai-video-editor/blob/main/color_engine/optimizer.py)
- [15] [Adaptive LUT workflow](https://github.com/lcheng61/ai-video-editor/blob/main/docs/color-engine.md)
- [16] [Profiler](https://github.com/lcheng61/ai-video-editor/blob/main/color_engine/profiler.py)
- [17] [Local model guide](https://github.com/lcheng61/ai-video-editor/blob/main/docs/local-vqa.md)
- [18] [Implementation plan](https://github.com/lcheng61/ai-video-editor/blob/main/IMPLEMENTATION_PLAN.md)
