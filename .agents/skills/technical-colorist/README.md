# Technical Colorist

Use `$technical-colorist` to build a 33-point 3D LUT from an original clip and compare the result in the native Mac player. The tool writes a LUT and preview files. It leaves the original unchanged.

## Confirm the source profile

Run [Video Inspector](../video-inspector/README.md) first. Check DJI ColorGammaSxS and confirm the recording profile. Generic BT.709 stream tags alone cannot identify the camera mode. Separate mixed-profile batches. If you cannot confirm the mode, compare candidate LUTs in the inspector before creating a grade.

After [setup](../../../README.md#install-on-macos), run from the repository root. Replace the example paths and choose a new output directory for each run.

### Confirmed SDR Rec.709

```sh
source .venv/bin/activate
grade=.agents/skills/technical-colorist/scripts/grade.py
clip="$HOME/workplace/videos/DJI_0001_D.MP4"
python3 "$grade" "$clip" --profile rec709 --style natural --auto-wb \
  --preview --out reports/natural
```

### Confirmed Log

Provide a conversion cube made for the exact camera and recording mode. Use this example only with matching Log footage.

```sh
python3 "$grade" "$HOME/workplace/videos/log-clip.MP4" --profile log \
  --input-lut "$HOME/LUTs/camera-to-rec709.cube" --style rec709 \
  --out reports/conversion
```

The command requires `--input-lut` for Log and rejects it for Rec.709. The optional `--creative-lut` must accept Rec.709 and return Rec.709. Only unit-domain 3D cube files are supported.

## Choose a look

| Style | Contrast | Saturation | Auto exposure | Allows `--auto-wb` |
| --- | ---: | ---: | --- | --- |
| `rec709` | 1.00 | 1.00 | No | No |
| `natural` (default) | 1.00 | 1.00 | Yes | Yes |
| `cinematic` | 1.05 | 0.95 | Yes | Yes |
| `travel_log` | 1.04 | 1.08 | Yes | Yes |
| `night` | 1.02 | 0.95 | No | Yes |
| `golden_hour` | 1.03 | 1.04 | No | No |

The style name `travel_log` does not set the input profile. White balance is opt-in and needs enough candidate neutral pixels. Recorded Kelvin and tint describe camera settings. Do not reapply those settings as corrections.

For a custom look, pass `--preset-file` with a JSON file containing one preset object from [presets.json](scripts/presets.json). Contrast and saturation must be between 0.5 and 1.5. The two automatic switches take JSON booleans.

## Review the result

- Each clip produces `grade.cube`, `report.json`, `before.png`, `after.png` and `preview.png`. The report records gamma and RGB gains. The run also writes `batch.json`.
- With `--preview`, the player compares matching silent excerpts up to six seconds long. These 24 fps previews fit within 960 × 960. Use `--at 15` to start at 15 seconds. **Done** closes playback. The two preview MP4s remain in the output folder.
- The tool always samples originals, including when an LRF is available. Use `--mode quick`, `balanced` or `detailed` for 4, 12 or 30 samples, or `--samples N` for 1–100.
- For a folder of MOV, MP4, M4V or MKV files, optionally add `--recursive`, `--prefix` or `--suffix`. Keep output folders outside the source tree so future recursive scans exclude previews.

In Resolve, apply the generated cube once to the matching original. It includes any input conversion. Avoid a second conversion in the color management workflow. Review scopes, skin tones and playback at source resolution. A static LUT cannot adapt to changes within a shot or recover clipped detail.

[Agent instructions](SKILL.md) · [Grading tests](scripts/test_grade.py) · [Project guide](../../../README.md)
