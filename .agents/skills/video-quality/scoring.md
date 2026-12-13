# Reading quality scores

Each window receives a weighted mean of available scores, renormalized when measurements are missing. A frame with at least 98% near-black or near-white pixels scores zero. The clip score averages window scores. Each dimension also reports its own mean and number of usable windows. Thresholds are heuristic defaults for SDR. These scores are neither probabilities nor a calibrated perceptual standard.

| Dimension | Weight | Measurement and scoring anchors |
| --- | ---: | --- |
| Exposure | 25 | Worst of three penalties. Median luma scores 100 at 25–75%, zero at ≤2% or ≥98%. Near-black and near-white fractions score 100 at zero and zero at 25% and 10% respectively. |
| Detail | 20 | Normalized luma Laplacian variance scores zero at 0.0001 and 100 at 0.012. Texture, sharpening and noise affect the result. |
| Stability | 15 | Mean change in consecutive tracked translations scores 100 at 0.25 analysis pixels and zero at 8. Requires two usable comparisons. Subject motion can resemble camera shake. |
| Focus consistency | 10 | Largest relative sharpness difference between comparable adjacent frames scores 100 at 15% and zero at 90%. At least two comparisons are needed. Subject movement, cuts and focus pulls can change sharpness. |
| Flicker | 10 | Second-largest repeated reversal of coherent brightness shifts across a 6 × 6 grid scores 100 at 2 luma levels and zero at 25 on a 0–255 scale. Requires five frames. Slow pulses and events between samples may be missed. |
| Noise | 10 | Median absolute residual from Gaussian smoothing on smooth midtones scores 100 at 0.5 levels and zero at 6 on a 0–255 scale. Needs 3% usable pixels. Compression and downscaling can hide grain. |
| Color balance | 10 | Spread of median RGB channels among candidate neutral midtones scores 100 at 1.5% and zero at 10%. Requires 3% candidate pixels. A common scene color can be mistaken for a cast. |

Interpolate linearly between anchors and clamp to 0–100. Exposure, detail, color, noise and framing use the first frame. Motion, focus and flicker use the burst. Framing reports the normalized center of detected edges and their share in the outer 10% border. Over 70% there triggers an advisory without changing the technical score. This describes edge distribution only.

The original warnings remain. Dark means median luma below 10% or at least 20% of pixels below 1%. Bright means median above 90% or at least 5% of pixels above 99%. Low detail means variance below 0.0003. Other scored dimensions trigger warnings below 40. The legacy_clean_pct field retains the old three-flag pass rate. clean_sample_pct includes all warnings. Review times refer to the start of each window.
