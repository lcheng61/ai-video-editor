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
