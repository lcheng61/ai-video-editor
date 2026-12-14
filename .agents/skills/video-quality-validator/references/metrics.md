# Measurement and dependency audit

## Phase 1 instruments

All tools run on local arm64 CPU unless specified. FFmpeg may use VideoToolbox to sample frames with software fallback. No GPU is required. The current build accepts local MOV, MP4, M4V and MKV through the shared demuxer allowlist. Downstream libraries consume decoded arrays. The [test report](../../../../TEST_REPORT.md) records end-to-end timing and process memory. Individual component peak RAM and throughput remain unmeasured unless listed. Ratings below describe work and storage, not measured performance promises.

| Component and code license | Input and reference | Runtime, storage and Mac suitability |
|---|---|---|
| [FFmpeg filters](https://ffmpeg.org/ffmpeg-filters.html), FFprobe, [build-dependent license](https://ffmpeg.org/legal.html), local GPL 3+ | Video and audio. Single stream for checks. Aligned pair for PSNR and SSIM | Installed native. Decode cost grows with pixels and time. Decoder buffers plus one sampled image. Full timestamp scan can be slower than playback. |
| [VMAF](https://github.com/Netflix/vmaf), [BSD-2-Clause-Patent](https://github.com/Netflix/vmaf/blob/master/LICENSE) | Aligned luma sequences via libvmaf. Default CAMBI is single-ended | Native CPU filter ran locally. Multiscale feature buffers depend on resolution and thread count. Test pinned models and their redistribution terms before deployment. |
| [OpenCV](https://github.com/opencv/opencv), Apache 2.0 | Decoded RGB and grayscale. No external reference | Local CPU, linear pixel operations for HSV and fixed blur. Sample size bounded. Blur alone is ambiguous. |
| [NumPy](https://numpy.org/), BSD | Float arrays, no reference required | Native CPU. Histograms and quantile calculations use frame-sized working arrays. |
| [SciPy](https://scipy.org/), BSD | Arrays, optional reference | Native CPU. Already shared with profiling. No optimizer used in validation. Memory and cost depend on operation. |
| [Colour Science](https://github.com/colour-science/colour), BSD 3-Clause | Matched RGB patches in a common defined display space | CPU. Cost scales with patch count, capped at 4096 pairs. No camera color accuracy inferred. |

## Model candidates at initial audit

At the initial audit the editor environment contained no PyTorch models. See the Phase 7 update below. Apple Silicon CPU and MPS operator support, weight rights, exact runtime and RAM are unverified for every row. Decoded video tensors require temporal buffers. Image tools can use one RGB frame at a time. Memory includes weights and activations. Test a pinned checkpoint on CPU before MPS, use one model at a time and disable downloads during routine use. Do not install weights without approval.

| Project | Input, purpose and limits | Code and model constraints |
|---|---|---|
| [DOVER](https://github.com/VQAssessment/DOVER) | No reference. Technical and aesthetic video branches. Multiframe inference, domain dependent. Cannot judge artistic intent | [S-Lab 1.0](https://github.com/VQAssessment/DOVER/blob/master/LICENSE), noncommercial restriction. Check checkpoint separately. |
| [FAST-VQA](https://github.com/VQAssessment/FAST-VQA-and-FasterVQA) | No reference. Video fragments for overall perceived distortion. Sparse fragments may miss local failures | [Apache 2.0](https://github.com/VQAssessment/FAST-VQA-and-FasterVQA/blob/master/LICENSE) code. Check pretrained weights and decoder compatibility separately. |
| [IQA-PyTorch](https://github.com/chaofengc/IQA-PyTorch) | Image metrics on tensors. CPU feasibility depends on model. No temporal reasoning | [License file](https://github.com/chaofengc/IQA-PyTorch/blob/main/LICENSE) includes PolyForm Noncommercial. Check individual components and weights. |
| [LPIPS](https://github.com/richzhang/PerceptualSimilarity) | Matched image tensors. Feature-map memory scales with input area. Sensitive to alignment and intentional changes | BSD 2-Clause code. Verify backbone and learned weight terms independently. |

## Metric selection

- PSNR measures error power in matched samples. SSIM measures local structural agreement. MS-SSIM extends it across scales. Enforce compatible timing, geometry, levels, grading and editing before use. PSNR depends on code range. SSIM can hide small localized losses.
- VMAF models perceived degradation against a matched reference. Its score depends on model and viewing assumptions. [CAMBI](https://github.com/Netflix/vmaf/blob/master/resource/doc/cambi.md) estimates banding, including on an individual encode. Test native gradients and grain masking before setting thresholds. The Phase 0 smoke test only checks availability.
- BRISQUE and NIQE compare natural image statistics with learned quality or population distributions. They can respond to blur, noise and compression but penalize stylization. MUSIQ uses multiscale image representations for perceived quality. Its scores depend on training distribution. None requires a paired reference or tests temporal stability.
- NIMA estimates image rating distributions. CLIP-IQA uses image and text concepts. Both can reflect aesthetic priors. Neither should veto explicit preferences. LPIPS is a paired feature distance, unsuitable between Log and a creative grade.
- CIEDE2000 uses matched CIELAB colors. Use --patches with declared corresponding RGB triplets, for example `{"space":"Rec.709 gamma 2.4","reference":[[0.5,0.5,0.5]],"measured":[[0.51,0.5,0.5]]}`. The shared fingerprint code applies gamma 2.4 and BT.709 primaries with D65. No patch positions or skin identities are inferred from arbitrary footage.

## Color statistics

Samples use normalized display RGB after any verified technical conversion. Y prime uses weights 0.2126, 0.7152 and 0.0722. Histograms have 64 bins. Hue uses degrees with channel spread above 0.05. Other histograms span 0 to 1 and exclude out-of-range values. Reported outside-display fraction counts pixels with any output channel beyond that range. Input decoding bounds RGB before the LUT. It cannot characterize source excursions lost during conversion.

Report P1, P5, P10, P25, P50, P75, P90, P95 and P99. Effective range uses P99 minus P1, midtone contrast P75 minus P25, and tail widths P99 minus P95 and P5 minus P1. Narrow tails can indicate compression. These are distribution proxies. They cannot recover a scene response curve. Local contrast uses RMS of Y prime minus Gaussian blur with sigma 2 sample pixels. Color spread is the norm of channel standard deviations after subtracting Y prime. High chroma means RGB range above 0.9. HSV saturation P95 is separate.

Neutral bias is the channel median residual from its gray mean on low-chroma midtones. Confidence is low below 100 selected pixels or 10% coverage, medium otherwise. This is a cast estimate with no calibrated illuminant temperature. No eligible region yields null. Channel floor and ceiling fractions count values at or beyond 0 and 1. Near-black and near-white use Y prime below .01 and above .99. Sample fractions are equally weighted. Color differences across clips describe distributions without asserting pixel alignment or artistic improvement. Thresholds in configs are provisional review triggers.

## Phase 2 artifact screening

Professional runs these measurements on the decoded original signal before grading. Comparisons expose independent medians and descriptive changes. Different camera profiles, composition, range or timing can change every measurement. No comparison establishes causality or reference alignment.

### Native crops

At up to --samples uniform midpoints, FFmpeg extracts up to three unscaled, nonrotated RGB48 rectangles. Each is at most 256 × 256 pixels. Top-left positions follow 50%, 15% and 85% of available travel, rounded down to the codec grid. Coordinates are [x, y, width, height] in coded pixels. Flat patches have unavailable sharpness or edge metrics where evidence is insufficient. The report records all regions and the strongest crossing per metric per time. All thresholds are provisional and live in configs/professional.json.

- Detail is variance of the luma Laplacian in squared 0–255 levels. Sharpness divides this by mean squared Sobel gradient strength. Low ratios suggest soft edges. Directional bias compares horizontal and vertical gradient energies. Subject texture affects both. Neither proves motion blur.
- Noise reuses Video Quality's median absolute Gaussian residual in smooth midtones. Film grain can produce the same response.
- Blocking compares the median strength at repeated 8 and 16 pixel boundaries with off-grid mean differences, divided by that mean plus one. Periodic patterns can mimic blocks.
- Banding counts moderate steps with flat shoulders in locally monotone 31-pixel neighborhoods. Report the largest fraction across horizontal and vertical luma, red-blue and green-luma differences. This is a staircase proxy for posterization. Matched exports also have a separate CAMBI check.
- Halo is the fraction of strong isolated edges with a nearby opposite derivative over 12% of the main step. Require at least 32 eligible samples. It indicates possible ringing or oversharpening.

### Temporal scan

Stream 160 × 90 RGB48 samples scaled to 0–255 at original cadence with VideoToolbox requested first and software fallback. Pair each frame with its decoded timestamp via a local temporary text file. Discard the scan on missing, extra or non-increasing timestamps. Phase correlation estimates global translation. Compare the overlap using tile median RGB changes. Large residuals with incoherent changes or low structural correlation reset the detector across likely cuts. Cuts alone are descriptive.

- Four alternating coherent swings indicate potential exposure flicker or color pulsing. An isolated level change between stable windows is informational. Moving lights, colored reflections and deliberate changes remain ambiguous.
- Near-identical frames bracketed by change prompt duplicate or freeze review. The freeze threshold is 0.4 seconds. An entirely static sequence or a terminal hold is inconclusive. A near-black run with abrupt bright entry and recovery prompts blackout review. This check can miss isolated black frames in dark footage.
- Persistent aligned residuals and sustained loss of Laplacian detail prompt low-confidence review. Rotation, parallax, independent object motion, rapid cuts and downsampling can confound alignment. These checks do not identify true sensor noise or establish which frames are missing.
- Retain at most 100 cut times and 100 merged events per input. Record total cuts and omitted event count. Intervals are seconds from first decoded video PTS. Review native images in the editor before accepting a diagnosis.

## Phase 3 matched delivery metrics

After the [alignment checks](validation-policy.md), FFmpeg compares native frames by index without resampling or timestamp-based repetition. CSV seconds are relative candidate PTS. Exact per-frame count checks prevent partial filter output from being presented as complete. Full-length native decoding is separate from the small alignment descriptors.

- PSNR uses FFmpeg psnr_avg over all planes. Pool frame values by converting dB to normalized error power, taking the mean and converting back. FFmpeg log rounding limits precision. Exact identity appears as the string inf.
- SSIM uses FFmpeg All. MS-SSIM uses libvmaf float_ms_ssim. VMAF uses vmaf_4k_v0.6.1 at long edge 3840 or above and vmaf_v0.6.1 otherwise. The actual libvmaf version and selected model are recorded. Native-size scores on arbitrary small frames are diagnostic and uncalibrated.
- [CAMBI](https://github.com/Netflix/vmaf/blob/master/resource/doc/cambi.md) is a single-ended banding indicator extracted from the candidate in the matched libvmaf pass. Lower is better. It does not establish whether banding originated in the master. Keep the independent native staircase screen even with low CAMBI. The local gradient experiment in TEST_REPORT.md found nonmonotonic results.
- All except PSNR use arithmetic frame means. P05 and P95 are nearest-rank percentiles. Inspect P05 for similarity and P95 for CAMBI. Intervals group consecutive crossings with an exclusive end. Retain the worst 50 per metric, count omissions and retain all frames in CSV. Settings default to 32 dB PSNR, .94 SSIM, .96 MS-SSIM, 80 VMAF and 5 CAMBI. No aggregate score combines these measures.

## Phase 4 look measurements

The independent style module reuses the LUT analyzer's ColorChecker 2005 data, hue wheel and neutral ramp. Its test set includes 129 gray values, 24 offset hues at three saturation and three brightness levels, 1,024 deterministic off-grid triples and 24 chart patches. The reference patches overlap the standard analyzer chart. The validator uses its own limits and statistics. It never reads optimizer objective values or votes.

A display look uses display samples directly. A combined look uses raw input coordinates on both branches with a verified technical baseline. The nearest points on a 65-cubed technical lattice approximate input coordinates for chart targets. Check each patch_distance. A distance over .05 normalized RGB on either of the first two patches makes the skin comparison unreliable. These are standard patches, not detected people. Relative tone, tint, separation and hue changes are measured against the same baseline. Neutral and skin differences use CIEDE2000 between the two look outputs.

The isolated comparison omits the applied technical correction vector. It retains the strength mix, chroma compression, saturation and output levels. The full comparison includes conversion, corrections and baking. Only the isolated comparison supplies the artistic deviation checks. The baked grade must reproduce the recorded pipeline on every grid node with maximum absolute RGB error below 0.000002. A P95 bake ΔE00 above 2 on probe samples makes a passing signature inconclusive. Full and technical P99 values are absolute channel differences in normalized units. They are descriptive, not additive.

Tone checks cover black level, low and high means, midtone and highlight slopes and maximum curve change. Split tone compares the tint difference at 12.5% and 87.5%. Hue uses wrapped angular differences only when both saturations exceed .06. A monochrome look can have no valid hue. The worst median hue-sector and saturation-sector changes share their P95 limits to catch localized changes. Separation measures distances between adjacent wheel outputs. Skin and neutral ΔE00, off-grid RGB and gamut limits are in configs/artistic.json.

Gamut evidence retains the raw outside fraction, maximum excursion in normalized 10-bit codes and fraction exceeding one code. The increase gate counts samples whose largest excursion grows by more than 1/1023. Changes elsewhere cannot cancel those excursions. This tolerance is a provisional engineering choice. No LUT values are clipped to meet it. An excursion on a synthetic boundary patch does not establish visible clipping on a scene.

## Phase 7 on-device option

[Apple Vision](https://developer.apple.com/documentation/vision/vncalculateimageaestheticsscoresrequest) revision 1 uses one decoded image without a paired reference. The installed SDK requires macOS 15+. The [overall score](https://developer.apple.com/documentation/vision/imageaestheticsscoresobservation/overallscore) ranges from −1 to 1 and incorporates failure and utility signals. Preserve the utility flag. The score has no calibrated relationship to audience preference. No temporal, semantic or artistic preservation claim follows. Vision is an Apple system framework distributed with the OS. No model files are copied or redistributed by this project.

Each input uses up to 12 sampled display frames bounded by 480 × 480, clipped and rounded to 8-bit RGB only for the temporary model input. PNGs have no explicit ICC profile. Review raw observations, medians and compute policy. Automatic scheduling may differ from CPU. Do not infer MPS, GPU or Neural Engine execution from automatic scheduling. See TEST_REPORT.md for measured times. The separate score never changes acceptance or batch ordering.

## Phase 7 isolated model update

DOVER, FAST-VQA-B and MUSIQ KonIQ now have optional isolated workers. See [local model setup](../../../../docs/local-vqa.md) and TEST_REPORT.md for source revisions, licensing, CPU and Metal observations. No-reference outputs use different raw scales. DOVER and FAST-VQA share the same technical backbone and head weights. Different sampling can change their estimates. MUSIQ assesses sampled display images and cannot measure temporal stability. Technical checks and style preservation remain independent. No model downloads occur at inference.
