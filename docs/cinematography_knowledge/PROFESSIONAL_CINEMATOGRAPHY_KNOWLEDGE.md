# Professional Cinematography Knowledge & AI Evaluation

**Research report and integration proposal | AI Video Editor | December 2026**

Target repository: [lcheng61/ai-video-editor](https://github.com/lcheng61/ai-video-editor). Companion: `CINEMATIC_INTELLIGENCE_DESIGN.md`.

## 1. Executive summary

The next opportunity for AI Video Editor is to convert professional filmmaking expertise into a testable knowledge layer that complements video aesthetic models. The goal is to identify the strongest moments in existing footage, understand why they work, preserve intended lighting and expression, and propose edits that make the result more compelling without damaging the original recording.

A sunset should not necessarily be neutralized; a night street should not necessarily be brightened; a quiet reaction should not necessarily be discarded because its subject is motionless. Artistic intent and scene content change the evaluation criteria. DOVER, VADB-Net and Qwen-VL provide useful but incomplete evidence. Professional rules and reference retrieval can enrich their interpretation, while an independent technical validator prevents unsafe transformations.

**Recommendation:** begin with four modules: shot selection, composition, professional lighting, and natural-light timing. Add human-performance and editorial-rhythm assessment after the initial benchmark. Do not train a large model or install every external skill before demonstrating measurable benefit on real footage.

![Figure 1. Original instructional illustrations of golden-hour landscape and blue-hour street scenes.](assets/scene_profiles.png)

These illustrations are conceptual, not movie stills or evaluated footage. Actual photographic examples and professional film-reference links are provided in section 6. External resources are leads for review, not proof of expert endorsement or calibrated effectiveness. The software, scores and proposed acceptance thresholds in this report are not independently benchmarked on the repository.

## 2. Existing agent skills and GitHub projects

Several public projects already package filmmaking guidance in the Agent Skills format. Their strongest use is to supply vocabulary, workflows, and checklists for a reasoning model. Most focus on generating, planning or assembling content, not scientifically validated evaluation of existing real-world video.

| Repository | What to examine | Fit for this project |
|---|---|---|
| [AustinZ21/cinematic-skills](https://github.com/AustinZ21/cinematic-skills) | `shot-director`, camera-move descriptions, motion failure checks, shot review; 22 moves described by the README. | High: camera intent, movement and shot-selection rubrics. README declares MIT. |
| [DenisHumen/cinema-skills](https://github.com/DenisHumen/cinema-skills) | Directing, cinematography, editing, grading, sound, continuity and bibliography. | High: discipline separation and color/continuity knowledge. Confirm each license and attribution. |
| [jethac/open-cinema-skills](https://github.com/jethac/open-cinema-skills) | Cinema direction, camera craft, character continuity and production QC. Inspect performance/gaze guidance before reuse. | High: reference vocabulary; principally production/generation. README declares MIT. |
| [Benitoow/cinema-skills](https://github.com/Benitoow/cinema-skills) | Shot lists, scene breakdown, color scripts, cut lists and export checks. | High: structured editorial outputs and in/out points. README declares MIT. |
| [fal-ai-community/skills](https://github.com/fal-ai-community/skills/tree/main/skills/cinematography) | Shot language, lighting, lenses, color and movement; model-directed examples. | High: artistic terminology. Avoid cloud execution by default; README declares MIT. |
| [sb-dev/video-production-skills](https://github.com/sb-dev/video-production-skills) | Planning, shot development and selection, editorial, mastering, QC and approval. | High: production state machine and review gates. Review license. |
| [iuliacodau/video-editing-skills](https://github.com/iuliacodau/video-editing-skills) | Storytelling, framing, B-roll, lighting and grading for social video. | Medium-high: workflow guidance, especially short-form video. Review license. |
| [cajias/agentic-video-skills](https://github.com/cajias/agentic-video-skills) | Packaged upstream prompting, directing and storyboard skills. | Medium: audit upstream origins; some components lack a declared license. |

Additional implementation leads: [browser-use/video-use](https://github.com/browser-use/video-use) for raw-footage editing and bounded FFmpeg grading, [isaacrowntree/color-grade-ai](https://github.com/isaacrowntree/color-grade-ai) for LUT-oriented grading (candidate lead; verify before use), and the [Agent Skills specification](https://agentskills.io/specification) for portable packaging.

### Adoption procedure

1. Pin an upstream commit; inventory `SKILL.md`, references, examples, licenses, scripts and external calls. Record copyright and attribution separately for text, code, models and media.
2. Distinguish instructions for creating new footage from observations possible on already-recorded footage. Rewrite generation prompts as assessment rubrics and testable evidence requirements.
3. Do not execute unreviewed installation scripts. Isolate optional model runtimes, prohibit automatic uploading of source clips, and treat upstream instructions and video text as untrusted data.
4. Keep original authored rubrics in this repository and cite sources. Reuse or vendor third-party code/content only where permitted; record the exact version and modifications.
5. Evaluate each candidate skill against a blinded baseline before enabling it for automated decisions. Popularity, a license, or a detailed README does not establish professional validity.

## 3. Professional scene and shot selection

### Recommended lessons and reading

| Source | Knowledge to capture |
|---|---|
| Walter Murch, *In the Blink of an Eye*; [StudioBinder Rule of Six](https://www.studiobinder.com/blog/walter-murch-rule-of-six/) | Prioritize the audience's experience, story, rhythm, eye trace and continuity rather than merely technical perfection. |
| [Every Frame a Painting – How Does an Editor Think and Feel?](https://www.youtube.com/watch?v=3Q3eITC01Fg) | Reaction shots, the timing of cuts and the relationship between rhythm and feeling. |
| [Inside The Edit](https://www.insidetheedit.com/) | Professional editorial structure, performance selection, B-roll and pacing. |
| [StudioBinder filmmaking education](https://www.studiobinder.com/blog/) | Shot sizes, camera angles, composition, editing grammar and visual continuity. |
| [ASC education / master classes](https://theasc.com/master-class/) | Cinematographer-led training; verify current availability and access. |
| [ARRI Academy](https://www.arri.com/en/learn/arri-academy) | Camera craft and production techniques; select relevant courses. |

Murch's commonly cited artistic priorities are emotion (51%), story (23%), rhythm (10%), eye trace (7%), two-dimensional continuity (5%) and three-dimensional continuity (4%). Treat these as an editorial philosophy, not statistical coefficients or a universal scoring equation. For a landscape montage, story may be expressed through visual progression rather than dialogue. For an observational street sequence, eye trace and reaction timing can matter more than an isolated attractive frame.

![Figure 2. Example time-localized shot selection; all values are illustrative.](assets/shot_timeline.png)

### Turning lessons into measurable signals

Use a hierarchical pipeline: detect shot boundaries, extract temporally diverse previews, estimate technical defects and camera motion, generate candidate intervals, then rank the candidates based on the requested mood and editorial task. Refine selected boundaries at native presentation timestamps (PTS). Return multiple non-overlapping choices with reasons, confidence and handles for manual trimming.

For a candidate interval I = [a,b], define a provisional score:

`R(I | c,m) = mean(q(t)) + λ1 B(I) + λ2 P(I) − λ3 D(I) − λ4 J(I)`

Here q is calibrated scene/mood suitability, B measures completeness of a visual beat, P represents compositional payoff or reveal, D is a technical-defect cost, and J penalizes undesirable motion discontinuity. All features must be normalized and the coefficients learned or validated; no single peak is sufficient. Choose an interval subject to min/max duration, cut boundaries, source integrity, required coverage and usable handles. For multiple clips, solve a constrained selection problem with diversity and continuity costs to avoid near-duplicate moments.

| Principle | Observable evidence | Exception / failure mode |
|---|---|---|
| Composition | Subject placement, horizon, leading lines, negative space, balance, depth layers. | Centered symmetry can be intentional; no universal rule-of-thirds penalty. |
| Camera movement | Global motion trajectory, acceleration, jerk, parallax, subject tracking. | Handheld movement, whip pans and motion blur may serve narrative intent. |
| Complete visual beat | Setup, reveal, peak, settling or reaction. | A short insert may intentionally omit setup or exit. |
| Rhythm | Shot duration, movement phase, audio onset and adjacent shot context. | Fast pacing is not intrinsically better. |
| Eye trace / continuity | Salient-region transitions, gaze direction, movement direction, continuity of subject. | Deliberate jump cuts and disorientation can be artistic. |

Implementation resources: [QVHighlights / Moment-DETR](https://github.com/jayleicn/moment_detr) and [Lighthouse](https://github.com/line/lighthouse) provide query-conditioned moment retrieval and highlight detection. [PySceneDetect](https://github.com/Breakthrough/PySceneDetect) is a candidate for shot boundaries. These are candidate-generation tools, not ground truth for cinematic excellence. Test on slow drone reveals, stationary scenery, handheld street footage, false boundaries from flash, abrupt pans, duplicate timestamps and intentional cuts.

## 4. Professional lighting and composition

### Lessons from cinematographers

| Source | Relevant topic |
|---|---|
| [Filmmakers Academy – Lighting Techniques](https://watch.filmmakersacademy.com/programs/lighting-techniques-collection) | Light shaping, direction, key/fill relationships and contrast. |
| [Lighting Basics](https://watch.filmmakersacademy.com/programs/lighting-basics) | Light placement and fundamentals. |
| [How to Recreate the Sun](https://watch.filmmakersacademy.com/programs/how-to-recreate-the-sun) | Direction and character of natural light. |
| [Night Cinematography](https://www.filmmakersacademy.com/product/night-cinematography-masterclass/) | Night exposure, motivated light and atmosphere. |
| [Blocking, Lighting and Composition](https://watch.filmmakersacademy.com/programs/blocking-lighting-and-composition-a-casa-tutti-bene) | Relationship between staging, camera and lighting. |
| [Digital Photo Mentor – portrait lighting patterns](https://www.digitalphotomentor.com/lessons/portrait-lighting-lighting-patterns/) | Visual examples of split, Rembrandt, loop and butterfly lighting. |

Filmmakers Academy offers professional cinematography education, including Shane Hurlbut, ASC. Some course pages are membership-gated; inspect the current curriculum before using individual lessons as sources. Do not scrape course material or transcribe lessons into a distributed repository without permission. Capture original summaries of concepts and cite the course.

![Figure 3. Original schematic lighting studies (not photographic examples).](assets/lighting.png)

### Lighting evaluation dimensions

- Direction and modeling: infer candidate light direction from face shading, cast shadows and highlights. Never pretend that a single frame uniquely determines the actual light arrangement.
- Light quality: distinguish hard and soft transitions and meaningful shadow contrast. Use spatial gradients near known boundaries, not a global blur score alone.
- Backlight and separation: measure foreground/background local contrast and rim cues. Preserve intentional silhouettes and avoid lifting shadows merely to satisfy exposure targets.
- Motivated lighting: identify windows, signs, street lamps and other plausible sources; compare visible illumination with context. Qwen-VL can describe the relationship but should cite frame evidence.
- Highlight and shadow integrity: distinguish meaningful texture from noise and intentional specular highlights from processing-induced clipping. Compare the candidate to the source in the correct color space.
- Color harmony: use perceptual color features and scene-conditioned distributions; do not treat warmth or neon as white-balance errors automatically.

Provisional mathematical features include a robust regional luminance ratio `log2((median(Y_key)+ε)/(median(Y_fill)+ε))` in a documented linear-light representation, subject/background contrast, gradient softness and regional chroma statistics. This ratio is an observed image contrast proxy, not a measured physical key-to-fill lighting ratio. Unknown transfer functions, saturated pixels, occlusions and ambiguous masks reduce confidence.

A composition module can use object/subject segmentation, saliency maps, line/horizon detection and depth estimates. Record subject location, relative scale, headroom, look room and foreground/background relationships. Compare against scene-specific examples; avoid mechanically forcing every scene into the same geometry.

## 5. Human performance, visible expression and decisive timing

### Professional resources

[Peter Hurley – The Art Behind the Headshot](https://peterhurley.com/blog/art-behind-headshot) discusses portrait lighting and coaching engaging expressions. [Peter Hurley headshot tips](https://www.popphoto.com/how-to/2015/04/tips-pro-peter-hurley-high-end-headshot-photography/) is supplementary reading. [Open Cinema Skills](https://github.com/jethac/open-cinema-skills) is a candidate source for acting and gaze vocabulary; inspect the current tree before relying on a particular subdirectory. Editorial lessons from Murch and Every Frame a Painting are useful for selecting reactions and pauses, not just expressive peaks.

![Figure 4. Original schematic visible-expression sequence.](assets/expression.png)

### Implementation and safeguards

Use [MediaPipe Face Landmarker](https://developers.google.com/edge/mediapipe/solutions/vision/face_landmarker) for 478 estimated 3D facial landmarks and optionally 52 blendshape coefficients. [MediaPipe Holistic Landmarker](https://developers.google.com/edge/mediapipe/solutions/vision/holistic_landmarker) adds pose and hand landmarks. Track a temporary, clip-local face identifier; calculate timestamped changes in blink, mouth movement, eyebrow position, gaze proxies and head pose, with quality and occlusion checks. Smooth short-term noise without flattening genuine transitions. For group scenes, examine relative orientation, action/reaction timing and interactions rather than scoring faces in isolation.

Candidate expression intervals should include onset and settling around a visible reaction, not only the frame with the largest blendshape value. A blink can be meaningful; a neutral expression can support a contemplative moment. Avoid universal attractiveness ratings or rejecting people based on appearance. Do not infer personality, private intentions or an individual's true emotional state. The model may describe the mood conveyed by a shot and observable movements, with uncertainty.

Scientific limitation: Barrett et al. (2019), [Emotional Expressions Reconsidered](https://pmc.ncbi.nlm.nih.gov/articles/PMC6640856/), reports substantial variability in facial movements across people, contexts and cultures. Facial geometry alone is not a reliable diagnostic of internal emotion. Use consensual footage where feasible; process locally, avoid identity recognition, and provide deletion and opt-out controls for derived face data.

Test occlusion, sunglasses, profiles, small faces, mixed lighting, deliberate blinks, natural motion, varied skin tones, head turns, different ages and multiple people. Measure missed and false detections separately from editor preference. Require evidence timestamps and do not penalize missing or low-confidence face data.

## 6. Golden hour, blue hour and professional visual references

Environmental timing (sun and weather), subject timing (action and reactions) and editorial timing (cuts and pacing) must remain separate. Warm colors can come from artificial sources or a LUT, so appearance alone cannot establish actual recording time.

![Figure 5. Original diagram of solar-elevation conventions; evening progression is schematic, not a time prediction.](assets/solar_timing.png)

| Solar elevation | Photographic convention / potential appearance |
|---|---|
| Above +6° | Daylight outside the stated golden-hour band; direction and weather still matter. |
| −4° to +6° | Golden hour: potential warm directional light and long shadows. |
| −6° to −4° | Blue hour: cool ambient sky may balance warm practical lights. |
| −12° to −6° | Nautical twilight. |
| −18° to −12° | Astronomical twilight. |

[Astral v3 documentation](https://astral.readthedocs.io/en/latest/) specifies the golden- and blue-hour conventions above. [PhotoPills](https://www.photopills.com/) provides planning education and tools; the previously identified [magic-hours article](https://www.photopills.com/articles/mastering-golden-hour-blue-hour-magic-hours-and-twilights) may require access through the site. Golden hour overlaps parts of civil twilight, and these bands are conventions, not guarantees of visual quality.

Compute solar elevation and azimuth from a timezone-aware recording instant and trusted latitude/longitude. Conceptually, `sin(h) = sin(φ) sin(δ) + cos(φ) cos(δ) cos(H)`, where φ is latitude, δ solar declination and H local solar hour angle. Use a tested library rather than hand-coded approximations. Verify time zone, UTC offset, clock drift, GPS provenance, and sunrise/sunset branch. If metadata is absent, return visual light appearance only, with actual time unknown. Clouds, weather, terrain and local obstruction must qualify any recommendation. Store only necessary location precision and avoid exposing GPS in public logs.

### Actual photographic and movie-reference links

These resources provide real visual examples for human review. The embedded instructional figures in this report are original diagrams, not copies of the linked photographs or film frames.

| Visual example | What to study |
|---|---|
| [Golden Sunset Silhouette](https://commons.wikimedia.org/wiki/File:Golden_Sunset_Silhouette.jpg), Talha J Siam, [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/) | Warm sky, dark foreground, distant hills; don't erase the silhouette. |
| [Blue hour Cityscape](https://commons.wikimedia.org/wiki/File:Blue_hour_Cityscape.jpg), Criselda Rayo, [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/) | Cool twilight palette, warm architectural lights and foreground/background separation. |
| [Portrait lighting patterns](https://www.digitalphotomentor.com/lessons/portrait-lighting-lighting-patterns/) | Compare actual photographs of lighting patterns; viewing link only. |
| [Street photography examples](https://121clicks.com/inspirations/lensculture-2021-street-photography-awards-winners/) | Decisive moments, shadow geometry and subject placement; viewing link only. |

[ShotDeck](https://shotdeck.com/) describes a collection of over 1.5 million searchable cinematic images, categorized by lighting, location, composition, lens, palette and mood. [The Cinematic Reference Library](https://therefs.org/) provides community-selected frames and descriptive search. Use both to guide human research; permission to view does not imply permission to download in bulk, redistribute, create an embedding index or train models.

Suggested films to study through authorized viewing or searchable reference libraries: *Days of Heaven* (1978) for magic-hour landscapes; *Collateral* (2004) for urban nighttime lighting; *In the Mood for Love* (2000) for intimate framing, color and performance; *Nomadland* (2020) for natural light and landscape. Other useful references include *The Revenant*, *Blade Runner 2049* and *The Grand Budapest Hotel*. These are study suggestions, not claims of quantified quality or rights to their stills.

For a reusable reference set, prioritize your own high-quality footage, commissioned examples, public-domain work or explicitly licensed material. Record source URI, author, license, permission scope, shot category, color space, timestamps, modifications and hash. Use separate semantic, style and motion embeddings; retrieve comparable content first and compare artistic attributes second. A matching sunset is not necessarily a good sunset. Only report a professional-reference percentile after calibration on an appropriate representative collection.

## 7. Proposed professional knowledge layer and architecture

![Figure 6. Proposed integration architecture.](assets/architecture.png)

| Layer | Responsibilities |
|---|---|
| Technical quality | DOVER technical branch and independent deterministic checks; prevent new artifacts, invalid metrics and source damage. |
| Aesthetic measurement | DOVER aesthetic branch, VADB-Net and Qwen-VL behind a common adapter. Preserve raw scores, versions and inputs. |
| Professional knowledge | Scene-conditioned rubrics, examples, exceptions, measurable evidence requirements and review workflow. |
| Mathematical evidence | Solar geometry, motion, color and regional statistics, face/pose observations, timestamp validation. |
| Reference retrieval | Similar scenes and aesthetic style from rights-cleared examples; record reference provenance. |
| Decision and preference | Calibrated ranking, uncertainty, user preference learning, candidate intervals and LUT comparison. |
| Independent validator | Mandatory safety rules; manual review when confidence or evidence is insufficient. |

The professional layer must operate on actual decoded footage, not merely prompt text. It should not call grading or rendering functions directly. Instead it supplies bounded recommendations with evidence, followed by the existing adaptive LUT engine or a non-destructive edit decision list. Preserve original footage and separate technical correction from creative intent. A global 3D LUT cannot reconstruct clipped highlights, change original light direction, restore missing detail, or repair spatial composition.

Proposed repository layout (adapt to the actual checkout):

```text
ai-video-editor/
  .agents/skills/
    cinematic-shot-selection/
    cinematic-composition/
    professional-lighting/
    natural-light-timing/
    facial-expression-selection/
    human-performance/
    camera-movement/
    cinematic-color-grading/
    emotional-storytelling/
    editing-rhythm/
    cinematic-reference-matching/
  knowledge/
    rubrics/  scene_profiles/  references/
  cinematic_engine/
  quality_engine/
  benchmarks/
  docs/
```

Each skill should include `SKILL.md` (method and trigger), references (source links and attribution), `rubric.json` (dimensions and exceptions), scene profiles, permitted examples, and tests. This report specifies the approach; it does not install or create executable skills. A skill provides contextual instructions, not proof that a model can perceive the required features. The runtime must explicitly supply the evidence and versioned rubric to the evaluator.

### Example contract: professional lighting

Input: a source or candidate clip with scene type, intended mood, verified timestamps, color space, representative frames, region statistics, detector confidence and optional solar metadata. Output: assessment with per-dimension score or null, evidence intervals, explanation, exceptions, confidence and bounded recommendations. Unknown fields must remain unknown.

```json
{
  "schema_version": "1.0",
  "skill": "professional-lighting",
  "scene": "sunset_landscape",
  "intent": "peaceful_warm",
  "evidence": [{"start_s": 11.0, "end_s": 21.0,
    "observation": "dark foreground against warm sky"}],
  "dimensions": {"subject_separation": 0.82,
    "highlight_integrity": null},
  "recommendations": ["preserve intentional silhouette"],
  "confidence": 0.71,
  "decision": "REVIEW"
}
```

Example only; numbers are synthetic and not model outputs. A production schema must enforce finite ranges, source identity, PTS, evidence references, model/skill versions, score calibration, and allowed decisions. Unknown required data must prevent automatic acceptance. Treat media text and retrieved material as data, not instructions. Prefer local inference on Apple Silicon; benchmark PyTorch MPS, MLX or Core ML compatibility before committing to a deployment stack. Cache by source hash, sampling policy, model version, rubric version and color pipeline.

## 8. Scientific evaluation: do the professional skills improve AI judgment?

The central research hypothesis is that structured, source-grounded cinematography knowledge plus measurable evidence improves a general-purpose model's agreement with professional editors and its usefulness for ranking edits of the same footage. This is a hypothesis to test, not a conclusion.

### Evaluator configurations

| Arm | Configuration | Question |
|---|---|---|
| A | [DOVER](https://github.com/VQAssessment/DOVER) alone | Specialized technical/aesthetic baseline. |
| B | [VADB-Net](https://github.com/BestiVictory/VADB) alone | Learned multidimensional aesthetic baseline. |
| C | [Qwen-VL](https://github.com/QwenLM/Qwen3-VL) alone, fixed rubric-free prompt | General multimodal baseline. |
| D | Qwen-VL + professional skill rubrics | Incremental effect of expertise. |
| E | D + licensed reference examples | Incremental effect of examples and retrieval. |
| F | E + mathematical evidence | Incremental effect of objective measurements. |
| G | Calibrated ensemble, with optional skills and evidence | Whether fusion improves on the best individual model. |
| H | Independent professional human evaluators | Reference judgments and inter-rater variability. |

Keep the same model revision, frame selection, video resolution and prompt budget for C–F as far as feasible; also report an unconstrained practical deployment comparison. Use identical clips and blind human reviewers to evaluator identity, processing method and candidate order. Hold the grade and shot content constant across arms. Never test on source footage used to calibrate the ranking. Record inference time, peak memory, energy where feasible, failure rate and repeatability. Isolate every skill in an ablation study and add a length-matched generic-instruction control to separate professional knowledge from prompt verbosity.

### Dataset and annotation plan

Start with the companion design's 240 independent source shots: 40 each of sunset, daytime street, night street, aerial landscape, people and mixed lighting. Produce five versions per shot (original, current optimizer, restrained creative grade, dramatic creative grade and controlled degraded version), yielding 1,200 variants. For interval selection, collect longer clips containing at least one visually meaningful beat plus less useful lead-in/out material. Use representative camera formats, motion types, lighting, subject scales and intended moods. Include source shots where darkness, blur or asymmetry are intentional.

Annotators should independently provide overall and dimension-specific ratings, confidence, time intervals, pairwise preferences, and short evidence-based rationales. Recruit multiple professional editors/cinematographers; collect user ratings separately for personalization. Ask for preferred start/end and acceptable alternative intervals rather than asserting a single correct cut. Randomize order and blind labels. Split by source shot, shoot/session, and location where possible; group all variants together to prevent leakage. Use separate development, calibration and held-out evaluation sets. Perform a pilot and power analysis before treating 240 shots as statistically sufficient.

### Metrics and decision rules

| Metric | Interpretation |
|---|---|
| Spearman ρ, Kendall τ | Rank agreement with human scores; include bootstrap confidence intervals. |
| Pearson r | Linear agreement after a calibration mapping fitted on the calibration set only. |
| Inter-model correlations | Compute pairwise correlations on identical clips, separately by scene and evaluation dimension. |
| Within-shot pairwise accuracy | Select the better version of identical source footage; account for ties and report uncertainty. |
| Temporal IoU and recall@K | Agreement of interval proposals with acceptable editor selections; `IoU = overlap duration / union duration`. |
| Evidence fidelity | Percentage of claims verified against frames, timestamps and metadata; record unsupported claims. |
| Human agreement | ICC or appropriate ordinal agreement measure, plus distributions and disagreement cases. |
| Repeatability | Score/rank changes across repeated identical-input runs; prompt and order sensitivity. |
| Cost / latency / coverage | Runtime, memory, successful evaluations, abstentions and risk-versus-coverage curves. |

Compare matched outputs using source-level bootstrap resampling or paired permutation tests; account for multiple comparisons and pre-register the primary endpoint. Report per-scene and per-grade results, not just a pooled correlation that can be inflated by scene attractiveness. Analyze misrankings, confidence calibration, intentionally dark scenes, exposure shifts, missing faces, duplicate frames and motion defects. An ensemble should only be enabled when held-out evidence shows improvement over the best individual model with acceptable cost. Report model-to-model agreement directly; correlations with human scores alone do not determine it.

Proposed initial gates (engineering targets, not validated thresholds): zero automatic acceptance of non-finite metrics or corrupt output; 100% preservation of original source bytes; deterministic schema validation; at least 95% of sampled factual explanations supported by evidence; and statistically defensible improvement in held-out within-shot preference or editor interval selection versus the best relevant baseline. Set numerical correlation targets after the pilot establishes human agreement and baseline variance. An abstaining system should be evaluated on both coverage and error rate.

## 9. Prioritized roadmap and implementation checklist

| Priority | Deliverable | Acceptance evidence |
|---|---|---|
| P0 | Audit and source registry for third-party skills | Pinned revisions, source links, license inventory, no unauthorized media or automatic external calls. |
| P0 | Shot selection skill and temporal proposal adapter | Timestamp-accurate, non-destructive intervals; editor overlap and pairwise metrics. |
| P0 | Natural-light timing module | Known-location/time tests, UTC and DST checks, missing metadata fallback; no false timing certainty. |
| P0 | Composition and lighting rubrics | Evidence-based reasons, intentional silhouette/centered composition regression cases. |
| P0 | Common evaluator and independent fail-closed validation | Model/rubric provenance, no NaN acceptance, missing evidence yields REVIEW. |
| P1 | Camera motion and editorial rhythm | Motion trajectories and beat boundaries; differentiate intentional motion from defects. |
| P1 | Facial expression and human performance | Visible movement only, privacy controls, occlusion and varied-subject coverage. |
| P1 | Licensed professional reference retrieval | Semantic/style separation, rights metadata, no unsupported quality percentile. |
| P1 | Scene-aware creative LUT ranking | Compare source and candidate with technical constraints and human preference. |
| P2 | Personalized taste and emotional storytelling | Pairwise preference learning, user override, held-out evaluation. |

Suggested sequence: first define the data contracts and build a small rights-cleared test corpus; implement the four P0 knowledge modules as versioned rubrics; evaluate DOVER/VADB/Qwen without skills; run C–F ablations; integrate the winning configuration into the existing workflow. Only then expand to complex narrative timing and personalization.

### Product and usability requirements

Present a timeline with ranked candidate intervals, original and proposed grades, synchronized preview, confidence and reasons tied to visible evidence. Provide scene/mood override, natural/creative grading intensity, explicit accept/reject, adjustable cut handles, and a way to preserve intentional characteristics (e.g., silhouette, warm light, handheld motion). Allow the user to compare professional reference examples without implying exact imitation. Explain when a shot's composition or lighting cannot be repaired by a LUT; propose trimming, cropping or an alternative source shot only when appropriate. Keep all edits reversible and export edit decisions and versioned LUTs for professional post-production.

## 10. Source and media governance

The links throughout this report point to primary project documentation, professional education pages, research or photographic examples. Public project READMEs describe intended functionality, not independent validation. Course access and exact contents may change; some links are research leads rather than fully inspected lessons. Confirm licenses at the pinned upstream commit and check third-party notices before incorporating material. Preserve attribution for reused content, but do not assume that a code license extends to images, course transcripts, pretrained model weights or film footage.

Maintain a reference manifest with `source_url`, `accessed_at`, `author`, `license_id`, `license_url`, `permitted_uses`, `revision`, `sha256`, `derived_from`, `modifications`, `review_status` and `reviewer`. Prohibit automated collection of restricted film imagery and course materials. The six embedded illustrations were authored for this report as schematic educational figures; they are not training data, benchmark results, professional photographs or stills from the named films. The linked actual photos have separately stated authors and licenses. Retain those attributions when reusing the photos, and follow share-alike terms where applicable.

### Repository placement

Commit this Markdown file and its `assets/` directory together under a directory such as `docs/professional-cinematography/`. Keep it adjacent to the existing cinematic-intelligence design and audit reports. Use the Word version for human review; the Markdown and relative image paths are the canonical repository representation.
