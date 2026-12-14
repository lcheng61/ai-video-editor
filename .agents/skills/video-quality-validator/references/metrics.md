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

## Model candidates, deferred

No optional model or PyTorch is installed in the environment. Apple Silicon CPU and MPS operator support, weight rights, exact runtime and RAM are unverified for every row. Decoded video tensors require temporal buffers. Image tools can use one RGB frame at a time. Memory includes weights and activations. Test a pinned checkpoint on CPU before MPS, use one model at a time and disable downloads during routine use. Do not install weights without approval.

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
