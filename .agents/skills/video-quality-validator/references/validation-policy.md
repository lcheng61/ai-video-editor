# Technical screening policy

Run from the project root. The default professional preset decodes all frames for timestamps. Quick reads metadata and samples color only. Quick can miss damage. The [implementation plan](../../../../IMPLEMENTATION_PLAN.md) tracks later checks.

```sh
source .venv/bin/activate
python3 -m quality_engine validate /local/movie.mp4 --mode quick
python3 -m quality_engine compare /local/original.mov /local/graded.mov --candidate-profile rec709
python3 -m quality_engine validate-export /local/final.mp4 --reference /local/master.mov --spec delivery.json
```

Use --profile for a standalone clip or reference, --candidate-profile for the second video. Default auto uses explicit recording evidence. Supply rec709 only if verified. The shared library defaults to ~/LUTs. Each run creates a unique folder in reports. --out requires a new path. Use --samples 1 through 100 for uniform midpoints. No profile conversion is inferred from an image.

Example delivery.json for a trimmed export

```json
{"expected":{"width":3840,"height":2160,"bit_depth":10,"audio_count":1,"sample_rates":[48000]},"allow":["duration","frame_count"]}
```

Specify any of width, height, display_aspect_ratio, sample_aspect_ratio, rotation, fps, frame_count, duration, bit_depth, pix_fmt, chroma, audio_count, sample_rates, channels, layouts, codec_name, color_primaries, color_transfer, color_space, color_range, bit_rate, timing or sha256. Use report field types. Duration tolerance is one candidate frame. FPS tolerance is 0.001. Other fields use exact comparison. Use --checksum to record digests. An expected sha256 verifies the candidate only. Do not expect matching file hashes after encoding.

The reference establishes defaults. Explicit expectations override them. Allowed differences are intentional. Color tags, codec, pixel format and bitrate changes are advisory unless specified. Other unexpected differences and confirmed decode failures reject the delivery. Unknown values cannot pass a required check. The report uses HUMAN_REVIEW_REQUIRED for incomplete or ambiguous evidence, ACCEPT_WITH_WARNINGS for advisory findings and ACCEPT for a clean measured scope. Two-input comparisons never approve a creative transformation or certify equivalent content. Exit codes are 0 for completed screening, 1 for rejection, 2 for invocation or tool errors. Check the decision even when exit code is zero.

PTS gaps above 1.5 average frame intervals plus timestamp tolerance or non-increasing timestamps prompt review. Clock spread over 1.1 time-base ticks or 10 microseconds, whichever is larger, suggests variable cadence. Up to 20 intervals are shown. Stream endpoint differences over 100 ms prompt review. No content duplicate, actual lip sync or dropped-frame diagnosis follows from timing alone. Timestamps are seconds. Color sample points are requested seek times relative to the start. Decoder timestamps use stream PTS. Color warnings indicate review points only. Lighting, grain and stylistic tint require context.

## Phase 2 review policy

In Professional, candidate flicker, repeating color pulses, motion-bracketed freezes and abrupt black intervals require review. Native crop and other temporal cues are informational. These heuristics never reject a file. Decode failures and explicit delivery conflicts retain priority. Unavailable artifact scans require review. Paired runs preserve reference evidence in the reference record. They do not compare frame identity or judge artistic quality.

Read candidate.spatial.frames, candidate.temporal.events and issues.json for coordinates, measurements and suggested actions. Time ranges in the Markdown report are seconds. Candidate and reference spatial_changes are differences of clip medians, without shot or pixel alignment. Quick skips both artifact scans.

## Phase 3 matched export policy

Use professional validate-export with --same-grade only after confirming both files share the same grading, crop, timing and edit. Without the flag, Quick, standalone validation and ordinary compare retain technical screening only. The automatic gate can catch obvious changes but cannot establish creative equivalence.

Require decoded display Rec.709 on both sides with explicit BT.709 matrix, transfer, primaries and limited range. Planar YUV 4:2:0 8-bit and 10-bit are supported in matched pairs. Interlaced, HDR, Log, 4:2:2, unknown tags, mismatched native dimensions, rotation, sample aspect, format or counts are ineligible. Do not relabel or re-encode an incompatible master just to produce a score.

The gate accepts average frame-rate differences up to 0.001 fps, duration differences up to 0.1 frame and relative PTS differences up to the smaller of 2 ms and 0.1 frame. At each frame it compares mean RGB and low-frequency luminance signatures from the 160 × 90 motion scan. Differences above five levels or a substantially better adjacent reference match stop scoring. Severe compression may also trigger this gate. Very subtle grades, repeated content and small local edits can escape detection. The user's confirmation remains essential.

Paired comparisons retain HUMAN_REVIEW_REQUIRED unless hard technical requirements fail. A missing libvmaf filter, model or feature triggers a PSNR and SSIM retry with explicit unavailable results for the affected group. Missing basic filters leave paired metrics unavailable. Native artifact checks still run. The professional preset's encoding_review thresholds are preliminary investigation triggers. Review the worst intervals of each metric in the reference and candidate. Do not infer artistic preference or certify an export from high scores.

## Phase 4 look policy

Use validate-lut with one original and one or more candidates from the same clip. The source, actual camera conversion and original LUT must agree with the saved recipe. Metadata about the creative intent is descriptive. Technical conversions cannot stand in for a creative original. Preserve D-Log, D-Log M and D-Log 2 distinctions. Combined looks require the corresponding technical conversion. Unknown LUTs or a mismatched recipe produce unavailable evidence. A known standalone candidate without a recipe can only be compared as a whole, with an inconclusive isolation result.

New grade recipes record a local device, inode, size, modification and change-time tuple. It is a change detector, not a cryptographic video digest. Copying a clip may require regenerating its grade. Older recipes have filename-only evidence. The LUT hashes and node reconstruction checks apply to both generations.

The validator samples the same source pixels for all verified candidates. It excludes every listed training and optimizer validation time plus 1.5 nominal frame periods on either side. Quick requests four times and professional twelve unless --samples changes the count. Fewer than three makes positive preservation inconclusive. Variable rate or unverified cadence can only establish distinct requested times. Duplicate content remains possible. Native and temporal artifact screening concerns the original source. The LUT comparison evaluates virtual outputs on sampled pixels without rendering a new video.

- **preserved** means all applicable measured changes stayed within the provisional limits.
- **deviated** means a measured change exceeded a limit. Review the named dimensions before choosing a weaker adjustment.
- **inconclusive** indicates insufficient isolation, unreliable chart mapping, sparse samples or excessive bake error.
- **unavailable** identifies incompatible, missing or inconsistent inputs.

A technical rejection takes priority. Standalone validate-lut still requires human review for artistic approval.

## Closed-loop selection

Require source integrity and isolated artistic preservation. Reserve at least three frames each for selection and a single final check outside profiling. Each split must show mean gain of at least 0.005 and positive gain on at least 60% of frames. Gain measures reduced display midpoint error and limited clipping relief supported by tonal spread. Protect dark or strongly colored lighting. No sensor detail recovery is implied.

Reject growth above 0.002 in clipped fraction or 0.001 in excursion fraction, tail detail loss above 0.012, midpoint shift above 0.055 (0.012 protected), chroma change above 0.04 or temporal drift above 0.025. A qualifying split with any frame gain below -0.002 carries a warning. These are provisional normalized signal thresholds. Reoptimize only from selection feedback. Never retry from final test evidence. Keep the original when no adaptation qualifies.
