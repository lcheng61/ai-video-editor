# Project Instructions

## Environment
- macOS, Apple M5, 16GB RAM
- DaVinci Resolve Free
- Python
- FFmpeg
- Local AI models preferred

## Development Rules
- Reuse existing open-source libraries.
- Do not reinvent video processing algorithms.
- Keep implementation simple and modular.
- Do not read unrelated files.
- Never upload original video footage.
- Process 4K videos locally.
- Implement one feature at a time.
- Avoid unnecessary code refactoring.
- Keep test output concise.
- Document progress in PROGRESS.md.
- Use Git commits for completed features.

## Using repository skills
- Read the matching `.agents/skills/<name>/SKILL.md` and run its existing scripts from the repository root. The README lists available skills and dependencies.
- Keep video, frames, thumbnails, audio and playback on the Mac. Only return compact metadata, numbers and decisions to the agent. Preserve original files and keep final exports at source resolution.
- Use `.venv/bin/python3` or activate `.venv` before running python3. If the environment is missing, follow README.md. Never upload footage for diagnostics.
- Treat analysis and dry runs as read-only. For smart-trim ask which mode to use if unspecified. Only the user may approve a manual export in the local player. Auto mode requires explicit selection for the batch.

## Adding a sub-skill
- Put one capability in `.agents/skills/<name>/` with a matching SKILL.md name and a specific description. Include input, output, local dependencies, approval behavior and a reproducible Terminal example.
- Keep reusable commands in scripts/. Document any sibling skills required and add their shared Python dependencies to requirements.txt.
- Add a standalone scripts/test_*.py for automated checks using temporary local synthetic media. verify.sh discovers these tests. Keep interactive review out of automated tests.
- Update the README skill list and PROGRESS.md. Run ./verify.sh and inspect staged filenames before committing. Keep real media and local reports out of Git.

## Independent quality validation
- Use video-quality-validator for delivery requirements and original-file integrity. Run the standalone synthetic validator checks and ./verify.sh after validator changes.
- Keep validation decisions separate from the grading optimizer. Never treat an intentionally different grade as a reference for compression scoring. Record missing evidence as unavailable.
- Treat Phase 1 acceptance as scoped to technical screening. Keep human preferences and media local. Ask before major architecture changes, model installations or purchases.

Keep closed-loop validation and final test samples separate from profiling. Never tune retries on final test results or treat LUT acceptance as export approval.

For project quality review use quality_engine batch. Keep report folders, contact sheets, native stills and exported preferences local and outside Git. Leave all viewer approval decisions to the user.

Use advanced_ai only on request. Keep Apple Vision observations separate from validation decisions and optimizer feedback. Never install external models or download weights as part of validation.
