# Cinematic Intelligence Engine

**Technical design and implementation specification | v0.1 | 2026-12-14**

**Target repository:** [lcheng61/ai-video-editor](https://github.com/lcheng61/ai-video-editor)  
**Status:** Proposed design (RFC); not implemented or benchmarked.  
**Suggested repository location:** `docs/CINEMATIC_INTELLIGENCE_DESIGN.md`

## 1. Executive summary

The product should evolve from a technical footage evaluator and adaptive LUT optimizer into a local-first AI cinematographer and colorist assistant. Its new responsibility is to recognize the scene, infer or accept artistic intent, estimate cinematic quality, retrieve relevant professional reference shots, and suggest edits that improve the intended mood without damaging source fidelity.

The central question is not just whether a video is correctly exposed or free of defects. It is whether it communicates the desired feeling and whether its execution compares favorably with well-produced footage of a similar subject and style. A sunset can be peaceful, romantic or ominous. A street can be energetic, intimate or lonely. A single universal contrast or white balance target cannot represent these different intentions.

**Design decision:** introduce a Cinematic Intelligence Engine (CIE) as an optional, read-only analysis and ranking layer alongside the existing `color_engine` and `quality_engine`. Retain independent technical validation and require human approval for creative edits. Do not replace the established color engine with generative video manipulation.

The first release must produce a useful diagnosis and ranked alternatives, including a keep-original option, on a local Apple Silicon Mac. Professional-reference percentiles and personalized automatic ranking must remain disabled until independently calibrated. No model can certify that footage is objectively perfect, or guarantee that arbitrary footage can be turned into a great movie scene.

## 2. Goals, constraints and product definition

### 2.1 Goals

- Identify cinematic strengths and weaknesses in a clip or shot, with timestamps and evidence.
- Distinguish technical defects, aesthetic execution, artistic intent and personal preference.
- Compare footage with licensed, comparable professional references rather than generic Internet images alone.
- Recommend achievable changes: color, cropping, trimming, stabilization, shot selection or reshooting.
- Generate bounded creative grade alternatives using the existing LUT engine, score them, and preserve original footage.
- Learn the user's preference from explicit pairwise feedback, without uploading footage by default.

### 2.2 Non-goals and limitations

- Not a detector of a camera's named "Cinematic Mode." Acquisition mode is a metadata fact when available; cinematic appearance is a perceptual inference. Report these separately. Do not infer that shallow depth of field proves a particular capture mode.
- Not a claim of recovered clipped detail, synthetic depth of field, AI-generated lighting or automatic re-creation of a copyrighted film.
- Not a replacement for a director, colorist or nonlinear editing system. DaVinci Resolve remains the finishing environment.
- No universal score for emotional impact. Audience, culture, story and artistic intent influence preferences. Silent-shot assessment cannot establish complete narrative or audiovisual impact.
- No unlicensed training dataset, automatic public upload, destructive editing, or silent conversion of unknown Log/HDR profiles.

### 2.3 User-facing outputs

| Output | Purpose |
|---|---|
| Technical status | PASS, REVIEW, FAIL or UNAVAILABLE; independent of aesthetic score |
| Scene and intent | Scene distribution, detected moods, user-selected intent, uncertainty |
| Cinematic profile | Composition, lighting, color, depth, motion, temporal coherence and mood fit |
| Reference comparison | Matched references, attribute distances, comparable cohort and limitations |
| Edit proposals | Ranked original and candidate grades; non-color actions listed separately |
| Evidence | Frame IDs, timestamps, scopes, model versions and concise explanations |
| Personal preference | Optional separate user-specific ranking; never overwrites general assessment |

## 3. System architecture

```mermaid
flowchart TD
    A[Read-only source and project manifest] --> B[Decode and color contract]
    B --> C[Shot segmentation and sampling]
    C --> D[Technical evidence and validation]
    C --> E[Scene, mood and cinematic features]
    E --> F[Licensed reference retrieval]
    E --> G[Scene-conditioned aesthetic scorer]
    F --> G
    D --> H[Candidate proposal and screening]
    G --> H
    H --> I[Existing adaptive LUT engine]
    I --> J[Independent candidate validation]
    J --> K[Blind aesthetic and preference ranking]
    G --> K
    K --> L[Human preview and approval]
    L --> M[Approved LUT and Resolve handoff]
    L --> N[Local preference feedback]
    N --> K
```

The diagram describes proposed integration, not current repository behavior. The existing audit describes a bounded 12-parameter, ten-loss optimizer and separate quality validation; this proposal extends rather than replaces them. A coding agent must inspect the actual checkout, confirm entry points and reuse existing contracts before introducing new packages.

### 3.1 Processing stages

1. Resolve camera, primaries, transfer, range, orientation, frame timing and existing LUT transforms; fail closed on unsupported or ambiguous inputs.
2. Detect shot boundaries and lighting changes. Use decoded presentation timestamps (PTS), not frame-number estimates for variable-frame-rate sources. Analyze short clips as a single shot when appropriate.
3. Obtain representative frames and contiguous motion windows. Persist unique decoded frame identities and separate tuning, ranking and final-validation partitions where practical.
4. Score the original footage. Classify scene and possible moods, calculate visual attributes and optionally retrieve comparable professional references.
5. Ask for intent if unclear; default to preserving the original look. Build candidate grades from a small set of compatible base LUTs plus bounded refinements.
6. Run low-cost screening, then video-aware ranking for a small shortlist. Include unchanged original and conventional optimizer output as baselines.
7. Independently validate finalists on untouched evidence, compare against the original, and return a recommendation or abstain. Never automatically relax technical constraints to improve the cinematic score.
8. Preview, approve and export only explicitly accepted candidates; store decision provenance and allow reversal.

### 3.2 Signal contract

Use the existing verified display-referred SDR path for the MVP. Normalize candidate and reference inputs consistently for model inference, recording resizing, tone mapping and model preprocessing. Keep the scoring proxy distinct from the full-resolution rendering path. Never judge raw DJI Log footage against rendered movie footage without first applying an appropriate camera-to-display transform. Maintain explicit distinction between creative-only and camera-plus-look LUTs to prevent double conversion.

A later scene-linear or wide-gamut lane can handle physical exposure and adaptation. A global LUT cannot change composition, camera motion, depth of field or spatially selective lighting; those are separate editing recommendations. Preserve original scene lighting and the selected artistic base look unless the user asks to depart from it.

## 4. Cinematic evaluation framework

### 4.1 Dimensions and evidence

| Dimension | Measurable cues and learned evidence | Caution |
|---|---|---|
| Composition | Subject placement, saliency, leading lines, symmetry, horizon, edge distractions | Rule of thirds is optional, not a universal rule |
| Lighting and atmosphere | Local contrast, highlight transitions, light direction cues, haze, silhouettes | Cannot recover original lighting geometry from RGB alone |
| Color harmony | Perceptual palette, hue relationships, saturation, local color contrast | Do not assume neutral light or teal-orange is ideal |
| Spatial depth | Foreground/middle/background, occlusion, perspective, motion parallax | Monocular depth is relative and uncertain |
| Camera movement | Optical flow, global motion, jerk, residual shake, subject tracking | Intentional handheld motion may be desirable |
| Temporal coherence | Flow-aligned color residuals, exposure fluctuations, cut-aware consistency | Real moving lights and intentional changes are not flicker |
| Mood fit | Scene-conditioned visual language features and human-rated affect | Mood is subjective; inference is not user intent |
| Technical quality | Clipping, artifacts, focus, noise, cadence, transform validity | Severe defects gate candidates; artistic grain may be permitted |

For each dimension return a raw measurement or model output, calibrated score if available, reliability indicator, evidence and explanation. Missing evidence is null, not zero or a perfect score. Report which aspects are improvable with a LUT and which require a different edit or cannot be recovered.

### 4.2 Scene and intent taxonomy

Use multi-label scene probabilities (e.g., sunset/coast, mountain/aerial, daytime street, night street, interior, portrait, action, unknown). Maintain a separate mood vocabulary (peaceful, nostalgic, dramatic, mysterious, energetic, intimate, documentary/natural). The user may select or describe an intent. Inferred mood is a suggestion; explicit user selection overrides it. Mixed scenes may have multiple plausible intents.

| Scene and intended mood | Desirable tendencies | Changes to avoid |
|---|---|---|
| Peaceful golden-hour sunset | Smooth highlight rolloff, warm palette, silhouettes, stable movement | Neutralizing golden light, lifting intentional blacks, false detail recovery |
| Dramatic sunset | Controlled contrast, strong shapes, selective warm/cool separation | Oversaturation, new clipping, crushed foreground beyond intent |
| Mysterious night street | Low-key atmosphere, neon detail, depth, controlled shadows | Generic exposure lift, neutralizing colored signage, noise amplification |
| Nostalgic daytime street | Gentle contrast, readable subjects, coherent palette, observational movement | Forced teal-orange look, oversmoothing texture, indiscriminate stabilization |
| Natural mountain landscape | Atmospheric perspective, layered depth, detail, restrained color | Excessive dehaze, flattened distant tones, overprocessed sky |

These profiles are hypotheses and editable defaults, not rules that every professional shot follows. Day and night variants, weather, subject, genre and explicit creative intent matter more than scene labels alone.

### 4.3 Sampling and temporal analysis

Initial configurable proposal: 8–16 unique keyframes per shot for static attributes; 2–4 contiguous windows of 1–3 seconds for motion; include boundaries, worst-quality moments and changes in illumination. Respect model-specific sampling and resizing requirements, and report actual coverage. Use full-resolution or region-targeted sampling for localized artifacts. Long clips receive more windows; very short clips may be insufficient for independent temporal validation.

Separate tuning from candidate ranking and final holdout. If no independent final evidence remains, do not report a validated improvement. Keyframe order must be preserved for temporal models; shuffled frames are a negative control. Deduplicate decoded frames by identity, but do not treat legitimate static content as a defect. Aggregate robust medians and worst-tail measurements rather than means alone, while keeping a shot-level breakdown. Aggregate a clip by duration only for presentation, never hiding a failed shot.

## 5. Mathematics and decision policy

### 5.1 Scene-conditioned score

For video shot v, scene distribution p(c), and requested mood m, let S_i(v,c,m) be the i-th calibrated aesthetic dimension on [0,1]. Let w_i(c,m) be a nonnegative profile weight and a_i a predeclared evidence-availability indicator. Define:

$$
A(v,c,m)=100\frac{\sum_i a_i w_i(c,m)S_i(v,c,m)}{\sum_i a_i w_i(c,m)}
$$

$$
CQS(v,m)=\sum_c p(c) A(v,c,m),\quad \sum_c p(c)=1
$$

Here CQS is the proposed Cinematic Quality Score, not a probability of professional quality. For comparisons, use a fixed evidence mask across candidates and the original. If required dimensions are absent, scene probability is diffuse, or common coverage is insufficient, return REVIEW and optionally a partial profile rather than a comparable score. Never let an optimizer improve its score by making a difficult dimension unavailable.

Initial weight hypotheses (each column sums to 100). Keep technical quality as an independent gate, not a tradeable aesthetic term.

| Dimension | Sunset | Night street | Day street | General |
|---|---:|---:|---:|---:|
| Composition | 15 | 15 | 20 | 20 |
| Lighting/atmosphere | 25 | 25 | 15 | 20 |
| Color harmony | 20 | 20 | 15 | 15 |
| Spatial depth | 10 | 10 | 10 | 10 |
| Camera movement | 10 | 10 | 15 | 15 |
| Temporal coherence | 5 | 5 | 10 | 10 |
| Mood fit | 15 | 15 | 15 | 10 |

Fit weights and calibration against human judgments later. Store profile version and avoid duplicating correlated signals. A purely color-based edit should not receive credit for composition or camera improvements that did not occur. Freeze attributes that the candidate transform cannot legitimately change where possible, while allowing color-dependent visibility effects to be measured separately.

### 5.2 Measurable cues

For a properly decoded and color-managed SDR image, encoded luma Y' can be calculated as 0.2126 R' + 0.7152 G' + 0.0722 B'. It is not scene-linear luminance. For perceptual palette comparison, convert through a declared display white point and transfer to an appropriate perceptual space; use Delta E 2000 for compatible Lab samples, or a documented alternative. For HDR, require a separately validated metric and display mapping.

One possible palette distance uses optimal transport between weighted color clusters P and Q:

$$
D_{palette}(P,Q)=\min_{\pi\in\Pi(P,Q)}\sum_{ij}\pi_{ij}d(p_i,q_j)
$$

Use scene and subject masks where available; a histogram or palette match alone cannot establish composition or emotional fit. For camera movement, estimate robust global motion from tracked features, separate moving subjects, and evaluate time-normalized acceleration and jerk. For temporal color stability, compare registered overlapping regions across adjacent frames, masking occlusions and cuts; do not penalize intentional luminance changes. These features require independent synthetic and real-data validation before they affect automatic decisions.

### 5.3 Calibrated uncertainty

Calibrate raw outputs per model and appropriate domain using held-out human ratings (e.g., isotonic regression or a monotonic mapping). Estimate intervals by resampling shots or source groups and using model disagreement as a diagnostic. Do not equate softmax confidence with calibrated reliability. Track OOD detection, missing dimensions, model disagreement and effective sample size separately. For a candidate gain Δ = CQS(candidate) - CQS(original), use paired resampling where appropriate. Do not report formal confidence intervals from too few independent samples or from correlated duplicate frames.

### 5.4 Constrained adaptive editing

Let T_theta be the existing bounded grade transform. Search a small, compatible LUT family and a constrained parameter vector theta. The default goal is improvement in aesthetic intent while preserving the source and selected look:

$$
\theta^*=\arg\max_{\theta\in\Theta_{safe}}[A(T_\theta(v),c,m)-\lambda R(\theta)-\mu D_{look}(T_\theta(v),v_b)]
$$

R penalizes excessive offsets, and D_look penalizes unwanted deviation from the base grade v_b. The safe set requires known camera/color contracts, finite data and outputs, no unacceptable newly introduced clipping, stable LUT behavior, correct signal range, and independent technical validation. Constraints and thresholds must be versioned and evaluated at the correct signal stage. A pre-existing technical defect may allow manual review, but cannot be silently marked clean. Distinguish failure of the grade from limitations of the source.

Keep the existing differentiable/continuous heuristic optimizer for generating candidates; use black-box aesthetic models for reranking, not as an assumed differentiable loss. Evaluate original, current optimizer and 3–6 bounded creative candidates initially. Filter by technical validity; rank only valid candidates using a fixed profile and common evidence. Preserve a Pareto shortlist when color, mood and style retention trade off. Do not repeatedly query the final holdout to optimize parameters.

Candidate acceptance policy: reject invalid or unsafe outputs; review uncertain or low-coverage cases; recommend only if improvement exceeds a calibrated minimum meaningful difference and uncertainty supports it; otherwise keep original. Human approval is distinct from machine recommendation. No NaN, Inf, missing required score or failed model may produce an automatic recommendation. All output JSON must be finite or explicit null.

## 6. Learning from professional movie scenes

### 6.1 Reference library

Build a local library of properly licensed, public-domain (verified for jurisdiction/use), self-produced or explicitly authorized clips. Do not scrape copyrighted movies or assume that access to a film permits model training, redistribution or embedding publication. A reference can be useful for private comparison only if the applicable rights permit that use. Record rights for each permitted operation.

Each shot should include stable ID, source provenance and rights, capture/grade color contract, scene/mood/genre tags, shot scale, camera motion, duration, professional/human ratings with rater counts, semantic embedding, style embedding, motion embedding and measured visual attributes. Keep only assets and derived data permitted under the recorded license; do not commit media or private embeddings to Git by default.

### 6.2 Retrieval and comparison

Use semantic embeddings to retrieve content-matched neighbors (sunset to sunset, night street to night street) and a separate style representation to compare execution. CLIP-like embeddings are a useful semantic baseline but not a measure of artistic quality. Use cosine similarity with L2-normalized nonzero finite vectors; reject zero or incompatible vectors. Retrieve a diverse top-k across source productions and style families, not repeated frames from one film. Avoid ranking purely by filmmaker or title.

Show similarity by dimension: palette, tonal distribution, shot scale, composition, movement and mood. Do not treat proximity to an arbitrary movie frame as better quality. Professional reference ratings must be separately collected and matched to scene/intent and display conditions. A candidate can be excellent while deliberately differing from the nearest references.

### 6.3 Professional-comparison percentile

With an independently rated, representative reference cohort R for a given scene and mood, estimate the empirical percentile as the fraction of comparable reference shots scoring lower, with half credit for ties:

$$
P(v)=100\frac{\#\{r:s_r<s_v\}+0.5\#\{r:s_r=s_v\}}{|R|}
$$

Compute uncertainty by resampling independent production groups; show cohort definition, size, score version and interval where justified. Start by displaying reference similarity only. As a proposed launch prerequisite for percentiles, collect at least 100 independent comparable shots across multiple productions per supported cohort, and verify agreement with independent human evaluations. Increase the sample based on precision/power needs; 100 is not a universal sufficient size. Never label an uncalibrated CQS of 92 as "92% as good as Hollywood."

## 7. Model selection and local deployment

The following research supports feasibility. Model capability is established in its published research domain, not yet on DJI footage or on the target Mac. Check code, model-weight and dataset licenses separately before integration.

| Candidate | Intended role | Limitations / implementation choice |
|---|---|---|
| DOVER / DOVER-Mobile [1] | Baseline technical and aesthetic video assessment | Trained for user-generated video quality; not a movie-quality judge. Benchmark CPU and published ONNX path first. |
| VADB-Net [2] | Rich multi-dimensional aesthetic scoring and descriptions | VADB has 10,490 videos annotated by 37 professionals. Validate released weights, licensing, input contract and domain transfer. |
| CineScale [3] | Shot-scale and cinematographic feature classification | Cinematic annotations do not establish aesthetic superiority. Check rights and motion/generalization limits. |
| CLIP [4] | Scene and reference semantic embeddings | Similar content does not imply similar style or excellence. Keep retrieval distinct from ranking. |
| Multimodal VLM | Scene/mood descriptions and evidence-grounded explanations | May hallucinate, overrate style or ignore temporal details. Constrain structured output; no sole decision authority. |
| VideoAesBench [5] | Evaluation of multimodal aesthetic understanding | Research reports incomplete capabilities across 23 models; use as a caution and benchmark inspiration. |

Start with deterministic features plus DOVER and a lightweight image/semantic encoder. Evaluate VADB as a challenger before committing to additional weights. Make model adapters pluggable, and freeze preprocessing and versions for any scored benchmark. A local VLM is optional: natural-language rationale can be built from structured evidence initially.

For Apple Silicon, benchmark CPU, PyTorch MPS where operators are supported, ONNX Runtime and Core ML where conversion succeeds. Do not assume every model can be accelerated or quantized without accuracy changes. Compare output parity and human ranking before choosing FP16 or quantization. Use proxy frames for ranking and full-resolution independent final checks. Cache by source hash, shot timestamps, color transform, model version, preprocessing and profile version. Record stage timings, peak memory, decode count and cache hits. Default to offline, explicit model installation, checksum-pinned weights and no silent cloud fallback.


## 8. Evaluator comparison: published evidence and implications

### 8.1 What is actually being compared?

DOVER is a video quality model with aesthetic and technical outputs; VADB is a dataset and VADB-Net is its learned scoring model; Qwen-VL is a family of general multimodal models, not one fixed aesthetic evaluator. A Qwen score depends on checkpoint, prompt, sampling, decoding, and calibration. Compare the specific DOVER and DOVER++ checkpoints, released VADB-Net heads, Qwen2.5-VL-7B-Instruct, Qwen3-VL-8B-Instruct and optionally Qwen3-VL-32B-Instruct. Record exact versions rather than assuming newer or larger is always better. The following results are published, not newly executed on the repository.

### 8.2 DOVER versus VADB-Net on a common benchmark

Peak-End-Net (July 2026 preprint, [6], Tables 1–2) reports the following in-domain overall aesthetic scoring results on VADB. These are the paper's benchmark implementations, not necessarily the unmodified downloadable checkpoints.

| Model | Spearman (SRCC) | Pearson (PLCC) | Kendall (KRCC) |
|---|---:|---:|---:|
| DOVER | 0.8606 | 0.8549 | 0.6636 |
| VADB-Net | 0.8576 | 0.8546 | 0.6587 |
| Q-Align | 0.8789 | 0.8694 | 0.6903 |
| Peak-End-Net | 0.8875 | 0.8853 | 0.7014 |

DOVER and VADB-Net differ by only 0.0030 SRCC; no superiority follows from this difference alone. Q-Align is a separate quality-oriented model, not Qwen-VL. Peak-End-Net is a research challenger, not a required dependency. In the same paper's zero-shot transfer from VADB to the DIVIDE-3K aesthetic target:

| Model | SRCC | PLCC | KRCC |
|---|---:|---:|---:|
| DOVER | 0.3998 | 0.4308 | 0.2747 |
| VADB-Net | 0.1799 | 0.1968 | 0.1228 |
| Q-Align | 0.4695 | 0.4842 | 0.3266 |
| Peak-End-Net (stage 2) | 0.5427 | 0.5773 | 0.3745 |

The original VADB paper [2] reports 0.9299 SRCC, 0.9305 PLCC, and 0.7704 KRCC (Appendix G, Table 8), but its own transfer experiment to DIVIDE-3K reports 0.42 SRCC and 0.46 PLCC (Appendix F, Table 7). Different training/split/target protocols produce different values; do not subtract or average those across papers to infer a model effect. The broad message is domain sensitivity, not universal VADB-Net inferiority. DOVER's original ICCV paper [1] Table 3 reports its aesthetic branch at 0.7489 SRCC / 0.7607 PLCC against aesthetic MOS on DIVIDE-3k; DOVER++ at 0.7683 / 0.7779. These native-domain results are not interchangeable with VADB-trained transfer results.

### 8.3 Qwen-VL versus DOVER on generated video

CineScope-Fuse (2026, [7], Table 4) reports a direct comparison on its Cine-AIGV generated-video benchmark (4,800 samples, 18 annotators in the benchmark description). DOVER was a fine-tuned regressor; Qwen2.5-VL was a prompted judge. This is evidence for the tested setting, not a deployment-independent comparison on DJI footage.

| Dimension | DOVER SRCC / PLCC | Qwen2.5-VL SRCC / PLCC |
|---|---|---|
| Spatial | 0.792 / 0.800 | 0.846 / 0.852 |
| Temporal | 0.841 / 0.846 | 0.871 / 0.876 |
| Prompt alignment | 0.738 / 0.746 | 0.876 / 0.881 |
| Overall | 0.817 / 0.822 | 0.858 / 0.862 |

Qwen's overall SRCC advantage is 0.041 in this study. Prompt alignment is particularly favorable to a language model and has no direct counterpart for naturally captured footage without a specified intent. The study reports 33 ms/video for DOVER and 465 ms/video for Qwen on its hardware (Table 2); these are protocol-specific and must not be advertised as Mac performance. VADB-Net is not included in this table.

### 8.4 Qwen aesthetic understanding (not correlation)

VideoAesBench [5], Table 3, evaluates aesthetic perception questions and descriptions; these aggregate percentages are NOT SRCC, PLCC, or pairwise grade preference accuracy. Closed questions require exact option matches; open answers are evaluated using an LLM against reference answers. The paper's abstract and Table 1 differ in video count reporting, so use its stated 1,804 question-answer entries rather than treating the count as independent clips.

| Model | Overall (%) | Visual form (%) | Visual style (%) | Affectiveness (%) |
|---|---:|---:|---:|---:|
| Qwen2.5-VL-3B | 48.36 | 46.66 | 49.31 | 51.36 |
| Qwen2.5-VL-7B | 56.54 | 56.08 | 55.34 | 59.35 |
| Qwen2.5-VL-32B | 59.42 | 57.53 | 63.93 | 57.99 |
| Qwen3-VL-4B | 57.48 | 56.03 | 60.67 | 56.78 |
| Qwen3-VL-8B | 59.17 | 58.77 | 59.88 | 59.21 |
| Qwen3-VL-32B | 66.69 | 66.09 | 70.36 | 63.14 |

A larger Qwen model can provide stronger artistic reasoning, yet even the 32B model has substantial error on this task. Use Qwen for scene-conditioned critique, intent interpretation, candidate pair comparison and explanation, not as the sole authority for technical correctness or calibrated scalar grading. Test the 8B first for local practicality, and compare 32B only if memory/latency allow. The table is historical checkpoint evidence, not a claim of current model leadership.

### 8.5 Missing evidence and the role of correlation

No verified common published experiment in the reviewed sources reports all three models on the same real-camera clips with the same human labels, nor a full model-to-model correlation matrix. Correlation against human MOS cannot reconstruct the correlation of model outputs with one another. Even high absolute-score correlation can hide poor ability to rank alternative grades of the same clip. Therefore the following matrix must be generated using actual paired outputs; unknown values are intentionally not replaced with estimates.

| Spearman on the same held-out clips | Human MOS | DOVER-A | VADB overall | Qwen fixed prompt |
|---|---|---|---|---|
| Human MOS | 1 | TBD | TBD | TBD |
| DOVER-A | TBD | 1 | TBD | TBD |
| VADB overall | TBD | TBD | 1 | TBD |
| Qwen fixed prompt | TBD | TBD | TBD | 1 |

Spearman measures ranking agreement; Pearson measures linear agreement; Kendall tau-b measures concordance with tie handling. All range from -1 to 1 and are not percentages of accuracy. Report confidence intervals and valid paired N. Report raw and calibration-set-mapped Pearson separately, never fit a mapping on the test set. Pearson/Spearman are undefined for a constant vector; report unavailable rather than zero. Report MAE/RMSE only on comparable calibrated scales. Model disagreement is useful when one evaluator reliably catches errors missed by another, but disagreement alone is not evidence of complementary signal.

### 8.6 Comparative design decision

| Criterion | DOVER | VADB-Net | Qwen-VL |
|---|---|---|---|
| Technical quality | Dedicated branch | Some aesthetics-related cues | Reasoned observations; not a validator |
| Artistic dimensions | Coarse aesthetic score | Multiple learned attributes | Flexible rubric and scene context |
| Intent / mood | Not explicit | Limited by fixed heads | Prompt-conditioned; fallible |
| Textual diagnosis | Not native | Comments used in training; inspect actual outputs | Natural-language explanation |
| Repeatability | Fixed inference with pinned inputs | Fixed inference with pinned inputs | Prompt/order/decoding sensitivity |
| Local compute | Baseline candidate | Measure on target | Higher expected cost; measure |
| Release role | Broad screening | Challenger / attributes | Shortlist critique and pairwise challenger |

Start with DOVER technical/aesthetic branches, VADB overall and applicable heads, and a pinned Qwen3-VL-8B rubric. Benchmark each independently and compare ablations. A fused scorer is justified only if a held-out test demonstrates materially better human preference agreement than the best single evaluator, with acceptable cost and no worse technical safety. Do not average raw model scores or treat DOVER as a mathematical ground truth. VADB's released dataset is CC BY-NC 4.0, while the repository describes code/models as CC BY 4.0 [8]; independently check all dependencies and any commercial rights before redistribution/training. The public dataset release includes 7,881 of the annotated clips [9].

## 9. Independent evaluator benchmark protocol

### 9.1 Dataset and human labels

Build a versioned test corpus of at least 240 independent source shots as an initial target: 40 each sunset/golden hour, daytime street, night street, aerial landscape, people, and difficult mixed lighting. Select varied locations, dates, cameras, motion, exposure, and artistic quality. Include both technically clean but uninteresting clips and artistic clips with intentional grain, silhouette, blur or unusual color. Do not imply this sample size guarantees statistical power. Use a pilot to estimate between-shot variation, rater agreement and detectable improvements.

For each shot prepare the source with a correct baseline display transform, current optimizer, restrained cinematic grade, dramatic grade, and deliberate failure candidate (e.g., crushed shadows, hue shifts, flicker or excessive saturation). Keep original and alternatives synchronized in frame selection and duration. Use separately validated intentional defects, without training on test clips. Add authorized professional reference footage as a distinct cohort; match content and intent before comparing quality.

Split by source recording/session/location or production group, never by frame or candidate. Proposed 60/20/20 train/calibration/test, with a separately collected future session for external validation. A 48-shot test split is modest: enlarge it if confidence intervals are wide. Audit overlaps with public training data where possible. Collect at least five independent ratings per held-out item where feasible, including cinematography/color professionals and the intended audience, and record separate cohorts. Use a color-managed display, fixed viewing conditions, random blind IDs, randomized order, repeat samples and an option for ties. Ask separate 1–7 anchored ratings for technical quality, execution, mood fit, and overall aesthetic quality. In a separate task ask which of two versions better fits the provided mood, with a tie/uncertain option. Do not expose model scores or filenames. Record human inter-rater agreement (ICC with declared model, or ordinal Krippendorff alpha) and uncertainty. Preserve genuine differences in artistic preference.

### 9.2 Execution matrix and reproducibility

- Run all three evaluators on identical decoded display-referred material and record each model's native input sampling; repeat with matched frame budgets as a sensitivity study. Use common shot IDs and PTS; provide the same color management and intent to models that support it.
- Separate no-intent overall rating from mood-conditioned comparison. For Qwen, freeze rubric, checkpoint revision, quantization, prompt hash, sampling FPS, max frames and decoding settings. Compare scalar scoring and randomized A/B judgments; repeat A/B with reversed order, and repeat on a subset across runs. Track order flips, invalid outputs, hallucinated evidence, and latency.
- Capture raw model scores, attributes, timestamps and failure codes; use explicit null for unavailable outputs. Compute coverage and report complete-case sample size, plus missingness by scene/model. No cherry-picking successful clips. Include DOVER-A, DOVER-T, fused DOVER, VADB overall, individual applicable VADB attributes and Qwen separately.
- Test single models, calibrated linear fusion, optional scene-conditioned fusion, and the existing heuristic baseline. Fit weights on training/calibration only, nonnegative regularized weights with simple held-out validation; prevent double counting correlated attributes. Compare to the strongest single model on locked test data. No optimization using the final evaluation cohort.
- Run unchanged identical candidate, grade-preserving re-encode, frame order shuffle, isolated local defect, abrupt cut, intentional silhouette, high saturation, daylight/night, and out-of-domain clips. Test prompt injection via text inside frames: treat frame text as data, not instructions.

### 9.3 Metrics and reports

For each model, score against human MOS overall and by scene, mood, and attribute. Report SRCC, PLCC, Kendall tau-b, calibrated MAE, coverage, confidence intervals, and runtime/memory. In addition to absolute scoring, calculate within-source pairwise win/tie accuracy and rank correlation of grade variants; a model that ranks beautiful landscapes above ordinary streets may still be useless for choosing the best LUT for one street. Define non-tie pair accuracy on pairs with a decisive human preference and report decisive coverage separately; report tie agreement and all-pair confusion as well. Use paired cluster bootstrap (e.g., 2,000 resamples by source/session, fixed seed) for confidence intervals and differences; never resample variants as independent shots. Report subgroup N, multiple comparison handling if making significance claims, and uncertainty rather than overinterpreting small groups.

Compute the full pairwise inter-model SRCC/PLCC matrix from same-shot outputs and plot scatterplots, rank residuals and disagreement examples. Compute correlation of candidate-minus-baseline deltas within source; measure model incremental predictive value using held-out ablations, not correlation alone. Compare model agreement on both clean shots and deliberately perturbed shots. Include reliability diagrams for predicted pairwise preference probabilities, Brier score, and abstention versus accuracy curves if calibrated probabilities are exposed. Record warm/cold throughput, p50/p95 latency, peak RSS/unified memory, quantization and thermal effects on the actual Mac.

Suggested artifacts: `predictions.jsonl`, `human_ratings.csv`, `splits.json`, `metrics.json`, `correlations.csv`, `subgroup_metrics.csv`, `disagreements.jsonl`, `benchmark_report.md`. Store private media and ratings outside Git; commit schema, fixture manifests and aggregated non-sensitive results. A row of `correlations.csv` should include split, cohort, model_a, model_b, metric, n, estimate, ci_low, ci_high, and configuration hash.

### 9.4 Proposed gates, not demonstrated performance

Require 100% pass on deterministic source integrity and invalid-input tests. For pilot usefulness, target held-out overall SRCC >= 0.60 and within-source non-tie grade preference accuracy >= 0.70, with confidence intervals and subgroup reporting; tune thresholds based on human agreement and practical effect before locking the benchmark. Target at least 95% valid structured model outputs in the supported cohort, and abstain on low confidence. For fusion, require a paired test-set improvement over the best single model with a positive lower confidence bound, or keep the simpler model. Require no unsafe output accepted in the defined regression corpus; this is not a guarantee of zero defects in production. Human review remains mandatory. Do not publish a professional percentile before cohort calibration and independent validation.

## 10. Implementation interfaces and data contracts

Proposed module names, subject to confirming actual checkout layout. Keep existing packages stable; introduce a separate optional package and adapters rather than rewriting working components.

```text
cinematic_engine/
  contracts.py       # validated immutable records
  scene.py           # shot segmentation and semantic labels
  features.py        # deterministic perceptual features
  evaluators/        # dover, vadb, qwen adapters
  calibration.py     # versioned mappings and uncertainty
  references.py      # rights-aware local search
  ranking.py         # candidate shortlist and abstention
  preference.py      # optional pairwise model
  orchestrator.py    # budgets, cache, state and cancellation
  cli.py             # assess, compare, benchmark
 tests/cinematic/    # unit, fixtures, integration, benchmark
```

The adapter interface must consume a normalized shot descriptor with source identity, timestamps, color contract, selected proxy frames and optional user intent, plus deadline and cancellation context. It returns typed raw scores, applicable dimensions, evidence timestamps, model identity, status and failure reason. The calibrator consumes raw output and a versioned calibration artifact. The ranker consumes only candidates that pass an independently produced validation result and must not alter it. Use a monotonic deadline for each run and check before and after expensive stages; do not hide overruns in retries. Run untrusted media decoding and model workers with resource restrictions. No shell interpolation of media names. Atomic writes and read-only sources are mandatory.

Example result (illustrative values, not measurements):

```json
{
  "schema_version": "1.0",
  "shot_id": "shot-001",
  "candidate_id": "base",
  "intent": {"scene": "sunset", "mood": "peaceful"},
  "technical_status": "PASS",
  "evaluator": {
    "id": "qwen3-vl-8b",
    "revision": "pinned-revision-required",
    "status": "ok",
    "raw_overall": 4,
    "raw_scale": "ordinal_1_7",
    "calibrated_overall": null,
    "evidence_pts_seconds": [0.5, 2.0],
    "limitations": ["uncalibrated"]
  },
  "decision": "REVIEW"
}
```

Schema constraints: stable IDs, timestamps within shot, finite bounded values for declared scales, explicit missing reasons, immutable provenance, known enums, no uncalibrated auto-approval, no hidden fallbacks. Separate acquisition mode metadata from inferred style. Include `source_sha256`, model weight checksum, preprocessing hash, prompt hash, calibration version and technical report reference in production records. Validate output using a strict JSON Schema or equivalent typed validator; reject unexpected non-finite tokens and model-authored file paths/commands. A Qwen prompt should provide the intended mood and rubric, ask for observations tied to timestamped evidence, separate observed from inferred, allow uncertain/NA, forbid inventing unseen details, and ask for constrained JSON only. In pairwise mode hide grade identity and ask which better expresses intent, with a tie and concise evidence. Treat output as untrusted data, never executable instructions.

Suggested CLI contract (not implemented):

```bash
python -m cinematic_engine assess --input clip.mov --intent peaceful --out report.json
python -m cinematic_engine compare --manifest candidates.json --out ranking.json
python -m cinematic_engine benchmark --manifest corpus.json --split test --out results/
```

Benchmark mode must load a locked configuration and fail on missing models rather than silently substituting one. The application may degrade gracefully to technical-only review when an optional evaluator is unavailable. Each run must preserve the input hash and produce an audit trail.

## 11. Product experience and preference learning

Use a shot browser with scene tags, technical status, aesthetic profile, confidence and review status. A selected shot opens synchronized original/candidate playback with identical timecode, color-managed display, waveform, vectorscope and optional reference comparison. Display an evidence strip for the exact timestamps behind a critique. Provide intent presets such as peaceful sunset, dramatic sunset, nostalgic street, natural travel and neon noir; allow custom mood and a keep-original choice. Distinguish model scores from calibrated professional percentiles. Do not label unsupported scores as objective cinema quality. Show technical and creative recommendations separately, with explanations of which changes a LUT cannot achieve. Offer cancellation, progress by stage, retry, undo, persistent decisions, batch queue and accessible keyboard navigation. Disable auto-apply until validation; export only explicitly approved LUTs and manifest/Resolve-compatible edit decisions when verified.

Personalization: collect blind A/B/tie decisions between two versions of the same shot. Learn a small regularized preference model over calibrated attributes and style features, using P(A preferred to B) = sigmoid(r(A) - r(B)) (Bradley–Terry for decisive pairs; use an explicit tie model or separate treatment). Hold out sessions, compare against the non-personalized baseline, and require improvement before activating personalized ranking. Start with an optional preference store, versioned weights and reset/export/delete controls. Do not infer sensitive traits or upload media/feedback by default. Keep personal scores separate from professional aesthetic estimates and allow the user to switch off personalization.

## 12. Engineering roadmap and release criteria

| Phase | Deliverable | Definition of done |
|---|---|---|
| P0 | Safety and signal contracts | Existing NaN acceptance and source-integrity issues addressed; independent tests pass |
| P1 | Evaluator adapters and harness | Three pinned evaluators run on same fixture manifest; failures and resource usage captured |
| P2 | Human benchmark | Blinded ratings, grouped splits, correlation matrices, paired preference metrics and uncertainty generated |
| P3 | Scene-aware shortlist | Intent and applicable attributes; validated candidates ranked; original retained; no automatic edits |
| P4 | UX and references | Synchronized review, licensed reference retrieval, evidence, approved export and recovery tested |
| P5 | Personalization | Consent, pairwise model, independent validation, reset and rollback |

First engineering sprint: inspect current repository interfaces; add independent technical regression tests from the prior audit; pin DOVER/VADB/Qwen versions and check license and installability; build a ten-shot smoke fixture manifest; implement model adapters and JSON schema; collect small pilot labels; produce the first real matrix. Treat the smoke dataset as engineering validation, not scientific evidence. Next, expand the corpus and execute the locked benchmark. Do not implement aesthetic optimization loops before establishing that the evaluator can rank alternative grades within the same shot.

Required regression cases: finite/NaN/Inf, unknown profile, HDR/SDR mismatch, black/white ramps, localized clipping, same-histogram shuffled frames, cuts, sparse short artifacts, duplicate PTS, variable frame rate, crop/aspect mismatch, intentional silhouettes, motion blur, failure of model download/inference, disk full, timeout/cancel, source hash mismatch, partial writes and malicious text in footage. Verify renderer and exported LUT agree with an independent reference implementation and a target Mac/Resolve round-trip. Tests should prove that aesthetic model failure cannot turn a technical FAIL into PASS. Test model output schema, deterministic cache keys, invalidation, and preview/export parity. Set explicit performance budgets after target-machine measurement; document hardware, OS, thermal state and clip duration.

## 13. References

1. Wu et al., Exploring Video Quality Assessment on User Generated Contents from Aesthetic and Technical Perspectives, ICCV 2023. https://openaccess.thecvf.com/content/ICCV2023/html/Wu_Exploring_Video_Quality_Assessment_on_User_Generated_Contents_from_Aesthetic_ICCV_2023_paper.html ; implementation: https://github.com/VQAssessment/DOVER
2. Qiao et al., VADB: A Large-Scale Video Aesthetic Database with Professional and Multi-Dimensional Annotations, NeurIPS 2025. https://arxiv.org/abs/2510.25238 (Tables 4, 7, 8); https://proceedings.neurips.cc/paper_files/paper/2025/hash/81846dc80cf522fd8205d5a9a0fe1bf8-Abstract-Datasets_and_Benchmarks_Track.html
3. CineScale project. https://cinescale.github.io/
4. Radford et al., Learning Transferable Visual Models From Natural Language Supervision, ICML 2021. https://proceedings.mlr.press/v139/radford21a.html
5. Li et al., VideoAesBench: Benchmarking the Video Aesthetics Perception Capabilities of Large Multimodal Models, January 2026 preprint. https://arxiv.org/abs/2601.21915 (Table 3).
6. Li et al., Peak-End-Net: A Peak-End Rule Inspired Framework for Generalizable Video Aesthetic Assessment, July 2026 preprint. https://arxiv.org/abs/2607.13941 (Tables 1–2).
7. CineScope-Fuse: Cross-Scale Semantic Fusion for Cinematic Aesthetic Assessment of Multimodal-LLM-Generated Videos, Applied Sciences 2026, 16(19), 9710. https://www.mdpi.com/2076-3417/16/19/9710 (Tables 1, 2, 4).
8. VADB model and code repository (licenses and released heads). https://github.com/BestiVictory/VADB
9. VADB dataset release and restrictions. https://huggingface.co/datasets/BestiVictoryLab/VADB
10. Qwen2.5-VL technical report. https://arxiv.org/abs/2502.13923 ; Qwen3-VL technical report: https://arxiv.org/abs/2511.21631

**Open issues before implementation:** verify the repository's current source interfaces, obtain compatible local model checkpoints, confirm licensing and target Mac capacity, collect independent human judgments, and run the common benchmark. All thresholds, schema examples and architecture decisions above are proposed, not validated results. Published benchmark statistics are not measurements of this application. No repository changes are required to review this RFC.
