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
