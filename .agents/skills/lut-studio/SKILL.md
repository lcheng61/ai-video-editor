---
name: lut-studio
description: Open the local LUT Studio browser tool pre-loaded with a clip, its vendor LUT and a creative look. Use to interactively review or hand-tune a grade without manual drag-and-drop.
---

# Open LUT Studio pre-loaded with a clip and its LUTs

Input — A local clip and, optionally, an adaptive-lut `adaptation.json` (or explicit `--vendor`/`--look` .cube paths). Output — A local-only browser tab
(`http://127.0.0.1:<port>/`) with the clip, vendor LUT and creative look already loaded — no dragging files onto the page. Work from the repository root.

```sh
.venv/bin/python3 .agents/skills/lut-studio/scripts/run.py --video "$HOME/workplace/videos2/clip.MOV" --adaptation reports/adaptive-lut-20261225-120000/adaptation.json
```

Without `--adaptation`, pass `--vendor` and/or `--look` directly:

```sh
.venv/bin/python3 .agents/skills/lut-studio/scripts/run.py --video clip.MOV --vendor ~/LUTs/camera-conversions/dji_dlog_rec709.cube --look ~/LUTs/Original/natural.cube
```

Use --help for options. The server binds to 127.0.0.1 only and serves nothing
beyond the specific clip/LUT/JSON paths given — never a directory listing.
Press Ctrl+C to stop it. Keep all media and previews on this Mac. Never
overwrite originals, publish assets or assume rights.

To review a grade right after generating it, prefer `adaptive-lut --preview`
(alias `--edit`) instead — it infers the vendor LUT, creative look and
adaptation.json automatically and pauses the CLI until you're done reviewing.
See [adaptive-lut](../adaptive-lut/SKILL.md).

**Interactive review needed:** Yes — this exists for human visual review; no
automatic pass/fail output.
