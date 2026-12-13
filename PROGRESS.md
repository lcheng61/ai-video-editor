# AI Video Editor

## Local analysis v1

Installed the repository skill with FFprobe metadata and streaming PySceneDetect cuts plus OpenCV sharpness, translation jitter and exposure metrics. VideoToolbox decoding falls back to software at startup.

Skill validation and local synthetic tests passed for UHD metadata, a known cut, highlights, blur, shake and source integrity. Resolve Free compatibility is screened against published limits. Import and playback in Resolve 21.2.1 and real DJI recordings remain untested.

## Smart trimming

Added smart-trim for local fixed, range and quality-based edge cuts. Manual mode plays the original and proposed range from source before asking for each approval. Explicit auto mode skips review. Stream copy preserves video resolution and originals.

Skill validation, analysis regression tests and synthetic UHD tests passed including decline, replay simulation, audio timing and overwrite protection. FFplay ran with dummy video and audio drivers on synthetic media. Visible playback, real DJI clips and Resolve import remain unverified.

## Single-window trim review

Manual mode uses a local Swift AppKit and AVKit player with before/after playback, scrubbing, keyframe handles, separate edge explanations and explicit save. Both modes now write a sibling _trimmed file and skip existing outputs. Native compilation and synthetic 4K checks passed for adjusted export, cancellation, audio duration, repeat runs and source integrity. Interactive controls require user review on the Mac.

## Portable skill setup

Added repository setup, Python dependency ranges, shared agent instructions, a skill index and media ignore patterns. The verifier checks skill metadata, compiles the Swift reviewer and discovers standalone synthetic tests across skills. The Swift module cache lives inside the ignored virtual environment for sandboxed verification.

Both skill definitions validated. A fresh Python 3.12 environment and a repeat setup passed local synthetic analysis and 4K trim checks on Apple Silicon. Other agent applications and other Macs have not been tested.
