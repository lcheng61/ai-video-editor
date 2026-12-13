# Video Inspector

Use `$video-inspector` to check resolution, frame rate, codec, camera settings and compatible DJI LRF companions. Default inspection reads metadata only. Optional profile detection also samples the image.

## Inspect a folder

After [setup](../../../README.md#install-on-macos), run from the repository root. Change the folder and choose a fresh output path for each run.

```sh
source .venv/bin/activate
inspect=.agents/skills/video-inspector/scripts/inspector.py
folder="$HOME/workplace/videos"
python3 "$inspect" "$folder" --out reports/metadata
python3 "$inspect" "$folder" --prefix DJI_ --suffix _D --recursive \
  --detect-profile --mode balanced --out reports/profiles
```

The input can also be a single MP4, MOV, M4V or MKV. Filters match the filename stem without the extension. A batch records failures in `batch.json`, continues with other clips and exits nonzero if any failed.

## Read the evidence

Open the clip's `report.json`. Check `metadata` for original dimensions and timing, `companion` for the pairing result, and `metadata.dji` for available camera model, gamma, white balance, tint, exposure index and lens. A `resolve_free` result of `check_import` means you should try the clip in Resolve.

With `--detect-profile`, the `recording_profile` section includes the basis for the estimate, declared modes, sample statistics and the actual stream used. Brightness, saturation and contrast are summarized at the 10th, 50th and 90th percentiles. Confidence ranks the evidence.

| Score | Interpretation |
| --- | --- |
| 0 | Inconclusive, unrecognized or conflicting evidence |
| 1 | Visual cues only, with agreement across at least 75% of four or more samples |
| 2 | Recognized HLG or PQ transfer tag |
| 3 | Explicit recognized camera mode or gamma label, including DJI ColorGammaSxS |

Use `--mode quick`, `balanced` or `detailed` for 4, 12 or 30 samples. Alternatively, set `--samples` from 1 to 100. Add `--original` to bypass LRF sampling. Generic BT.709 stream tags cannot identify a DJI Log variant. Confirm the camera mode before grading.

## Compare candidate LUTs

If you have local camera-specific unit-domain 3D cubes, compare each conversion with the same original excerpt. The native viewer requires a macOS desktop.

```sh
python3 "$inspect" "$folder/DJI_0001_D.MP4" \
  --compare-lut "$HOME/LUTs/first.cube" --compare-lut "$HOME/LUTs/second.cube" \
  --out reports/comparison
```

Each **Done** closes a temporary preview. The command neither grades the original nor selects a conversion for you. Once confirmed, use [Technical Colorist](../technical-colorist/README.md).

[Agent instructions](SKILL.md) · [Metadata tests](scripts/test_inspector.py) · [Profile tests](scripts/test_recording.py)
