# Independent validator architecture

## Phase 0 findings

The checkout contained AGENTS.md and fourteen skill guides. No ADAPTIVE_LUT_COMPATIBILITY.md, ADAPTIVE_LUT_SPEC.md, IMPLEMENTATION_PLAN.md, ARCHITECTURE.md or TEST_REPORT.md existed at audit time. The working ALCE implementation is in color_engine and [its walkthrough](docs/color-engine.md).

| Existing component | Reuse and boundary |
|---|---|
| AI Video Editor and Video Inspector | Local-only FFprobe command builder, stream metadata, DJI declarations and companion logic. Validation reads the original path and skips companion substitution. |
| Video Quality | Original RGB48 sampler, software fallback, existing spatial, noise, motion and flicker screening. Current sampled screening scores are unsuitable for independent acceptance. |
| Technical Colorist and LUT Library | Camera profile conflicts, exact DJI lookup, conversion checks and float OCIO transforms. No automatic Log substitution. |
| Video Color Profiler and LUT Analyzer | Shared camera resolver, quantiles, histogram bins and Colour Science patch differences. Optimizer acceptance scores and training pixels never enter the validator. |
| Color Viewer and Technical Colorist player | Existing local still sheets and Swift playback available for review. Validation scopes, timeline and approvals remain future work. |
| Color Validation and Adaptive LUT | Cube interpolation checks and bounded optimizer already exist. Separate held-out artistic judgement and feedback remain future work. |

## Phase 1 data flow

The video-quality-validator skill wraps `python3 -m quality_engine`. CLI orchestration loads local settings and constructs independent records for each input. integrity.py extends shared metadata with pixel-format descriptors, audio layout, exact source digest on request, and streaming decoded timestamps. It retains per-stream endpoints, counts and a bounded interval list. color.py handles one reduced frame at a time and retains numeric summaries. report.py emits a technical decision, structured issues and separate color evidence. No transformation writes media. Candidate and reference distributions are descriptive. No optimizer loss, perceptual score or arbitrary quality average participates in the decision.

Full decode cost scales with clip length. Per-stream state is bounded, frame summaries are capped at 100, FFprobe stderr is spooled to local temporary storage, and output folders must be new. Decoding may use substantial native buffers. No hard RSS or runtime limit is enforced. Batch caching and resumability are deferred. See [measurement methods](.agents/skills/video-quality-validator/references/metrics.md) and [policy](.agents/skills/video-quality-validator/references/validation-policy.md).

## Phase 2 spatial and temporal analysis

The default professional preset passes a temporary text stream to integrity.decode. Only relative video presentation timestamps are written. temporal.py consumes them in order during a second streaming decode with passthrough timing. The process discards mismatched streams. The shared scene analyzer estimates translation between adjacent frames. Aligned tile and structure tests reset histories at suspected cuts. A short history and capped event lists bound RAM. Disk usage for timestamps grows with frame count. No frames are cached.

spatial.py seeks the original at representative times, crops before conversion, then reuses the shared smooth-region residual and OpenCV gradients. Spatial checks use coded orientation. RGB signals remain in source encoding. The separate color path applies the validated camera conversion. The quick preset incurs neither artifact scan. Candidate warnings request human review. Content heuristics cannot trigger hard rejection. The same measurements are available for paired references without making claims of temporal or color equivalence.

## Phase 3 matched delivery validation

The professional validate-export command accepts explicit --same-grade confirmation. Only then does the existing temporal scan stream temporary frame timestamps, mean RGB values and low-frequency DCT coefficients to local scratch files. alignment.py checks decoded timing, technical metadata, display-space eligibility, mean color, spatial structure and adjacent reference frames before enabling quality metrics. The descriptors cannot prove identical editorial intent. Intentional grading comparisons stay outside this path.

encoding.py streams both original files through FFmpeg with native geometry and pixel formats. Matching by frame index follows the PTS checks. All scoring filters disable frame repetition. The command discards video output. It parses FFmpeg and libvmaf logs into temporary SQLite storage for exact nearest-rank percentiles, pooled measurements and bounded worst-interval lists. FFmpeg filter buffers and libvmaf internal allocations are additional to Python memory. Temporary log and descriptor storage grows with duration. The per-frame CSV remains local. No model download, dependency change or ALCE optimizer import is required.

Reference metrics reflect a known target signal. They do not score the original versus adapted LUT. A missing libvmaf group triggers a basic metrics retry. Every missing result carries a reason. See the [skill policy](.agents/skills/video-quality-validator/references/validation-policy.md) for the supported SDR subset.

## Phase 4 independent artistic preservation

The grade generator and validator share pure mathematical transforms in color_engine/pipeline.py. Generation retains its existing optimizer. Validation imports neither the optimizer nor its objective. quality_engine/artistic.py verifies the clip, look, technical conversion and candidate recipe, then reconstructs all grid nodes from the applied parameters. The recipe mode is a report label. Optimizer acceptance and loss fields have no role in the decision. New recipes record pipeline version and local source identity. Legacy recipes are marked explicitly.

quality_engine/style.py uses standard chart data and probes from the fingerprint engine with additional off-grid samples and independent deviation rules. The creative path measures style after conversion with the correction vector bypassed. Combined looks and the technical reference receive the same raw inputs in parallel. The report distinguishes isolated, technical, complete and baked changes. All successful candidates share a bounded in-memory set of sampled pixels outside their union of training and validation times. No frames enter the report. See the [methods](.agents/skills/video-quality-validator/references/metrics.md) and [policy](.agents/skills/video-quality-validator/references/validation-policy.md).

The CLI keeps the source technical decision separate from per-candidate signature results. For opt-in closed-loop grading, color_engine/loop.py manages bounded retries and verifies serialized LUTs. quality_engine/acceptance.py evaluates independent display statistics without optimizer scores. Selection feedback narrows parameter bounds. Only the finalist sees the separate test frames. A failed final check ends the search.

## Project review

quality_engine/batch.py runs the existing validator serially with shared tool and LUT metadata. A completed clip directory is renamed into place before progress is printed. Cache identity includes path, file identity, streaming SHA-256, profiles, versions, settings, specs, patches, library, viewer template and supplied LUT recipes. The batch summary sorts processing errors, rejections, review decisions and accepted clips by severity, issue counts, outliers and filename. For four or more usable values, a distance above max(0.10, 4.5 × median absolute deviation) from the project median marks a possible lighting or chroma outlier. This does not change technical acceptance.

quality_engine/viewer.py builds review.html from existing evidence, reuses color_engine.review for verified look panels and adds static scopes and one native still. The HTML runs without a server. Linked local media must remain accessible. Paired playback follows the reference clock with a 120 ms correction threshold, subject to browser seeking. The timeline shows sampled luma and chroma with detected cuts when available. It cannot establish frame alignment. Preferences remain separate from machine judgments.

## Phase 7 optional inference

The advanced_ai config inherits professional settings. During the existing display analysis, color.py retains at most 12 evenly spaced BGR previews, bounded by 480 × 480 pixels each. Float calculations continue unchanged. Only the Vision branch clips and rounds to 8-bit input. ai.py stages lossless PNGs in a private temporary directory and compiles Aesthetics.swift once per process. The revision 1 Vision request processes frames sequentially. The default allows system scheduling with one CPU retry after a failed request. Compilation has a 120 second limit and each inference invocation has a 90 second limit. Timeouts stop the attempt. Temporary inputs are discarded on return.

ai_quality.json carries the observation rows, median, compute policy and unavailable reasons. Technical and artistic evaluation never consume these fields. Batch keys include the macOS version, compute option, helper digest and inherited config. The synthetic benchmark reports process and largest child high-water marks separately. Compiler cost can dominate a cold start.

## Optional PyTorch models

Explicit --models selection activates quality_engine/perceptual.py. The editor process samples frames, verifies display conversion, checks checkpoint hashes and invokes quality_engine/model_worker.py with the isolated Python interpreter. Each model receives temporary sampled arrays. No training pipeline or video decoder is loaded inside the workers. Each worker uses strict state-dictionary loading and exits before the next model starts. Batch cache keys include the model selection, worker digest and checkpoint digests. After changing runtime or upstream implementation files use a fresh output directory. The raw model means and observations are for human review only. See docs/local-vqa.md.

## Blind study

color_engine.study coordinates profiling, optimization, independent quality checks and a two-stage local review. The technical baseline uses the verified display transform. The four look modes use the same pipeline and tetrahedral grid. For 4K the grid has 65 points per axis. Six requested evaluation times exclude profiling by more than 1.5 frame periods, with three used for preview. VFR or imprecise seeking can limit actual frame separation. The isolated style check excludes technical correction. The machine picks the highest positive qualifying gain among style-preserved adaptations, otherwise it retains the original. This preference prediction is separate from closed-loop acceptance and delivery validation.

Only unique sets of three 16-bit display previews appear as choices. Deterministic ordering uses the source digest. The review file contains image keys without mode labels. The output directory contains unblinded measurements, so review is procedural. A constant mode is selected by calibration agreement with ties resolved in order of original, technical, faithful, balanced and adaptive. The evaluation page is generated only after freezing. Neither stage changes production policy.
