# Algorithms and methodology

**AI Video Editor · implementation baseline [a6d44a8](https://github.com/lcheng61/ai-video-editor/tree/a6d44a8c16741af29d15d4ccbb3ac1cd4b911a83) · validator 0.8**

A technically valid export can preserve a grade that a viewer dislikes. An attractive grade can sacrifice highlight detail. This project measures those outcomes separately. Its central design choice is to **keep the selected look as the reference** and require evidence before changing it.

This paper follows one recording from camera identification through adaptation, independent review, delivery checks and a blinded preference study. It describes the implemented algorithms and their failure conditions. For installation and commands, see the [README](README.md). For measured runs, see the [test report](TEST_REPORT.md).

| Question | Evidence to inspect | What it can establish |
|---|---|---|
| Can this look be applied to this recording? | [Input contract](#1-color-and-camera-contract) | Compatibility with a known processing path |
| What does the LUT do? | [Lookup](#2-lut-representation-and-interpolation) and [fingerprint](#3-measuring-and-designing-a-look) | Response to specified input colors |
| What does this clip need? | [Profiling](#4-sampling-and-footage-statistics) | Display statistics and plausible correction targets |
| How is a candidate constructed? | [Pipeline](#5-the-adaptive-transform) and [objective](#6-the-ten-term-objective) | Why a bounded search selected particular parameters |
| Does the change survive independent checks? | [Style](#7-independent-artistic-preservation) and [feedback](#8-independent-selection-and-bounded-feedback) | Performance on additional probes and sampled frames |
| Did processing or delivery damage the footage? | [Artifact screening](#9-technical-spatial-and-temporal-evidence) and [reference metrics](#10-matched-export-measurement) | Specific review cues and matched-reference differences |
| Would a person prefer the result? | [Models](#11-optional-perceptual-models) and [blind study](#12-blind-preference-calibration) | Model estimates and, when collected, actual human choices |
| What has been demonstrated? | [Experiments](#13-results-reproduction-and-open-questions) | Measured outcomes and remaining uncertainty |

**Reading the evidence.** A standard defines a signal or measurement. A project rule chooses a threshold, weight or workflow. An experiment records what happened under particular conditions. All numerical decision limits in this paper are project rules unless explicitly attributed to a standard. They have no universal interpretation as quality percentages.

```mermaid
flowchart TD
    S[Original clip] --> M[Probe metadata and verify input]
    M -->|Unknown or conflicting| R[Inspect profile and conversion]
    M -->|Compatible| T[Technical display baseline]
    T --> O[Original creative look]
    O --> P[Bounded adaptation on training frames]
    P --> H[Optimizer holdout and baked table checks]
    H --> V[Independent style and selection checks]
    V -->|Bounded retry| P
    V -->|Eligible finalist| F[One final sample group]
    F -->|Pass| G[Candidate LUT]
    F -->|Fail| B[Retain original look]
    V -->|No eligible candidate| B
    S --> Q[Independent source inspection]
    G --> U[Human review and editor render]
    B --> U
    U --> E[Matched master versus delivery]
```

The diagram shows the optional closed loop. Ordinary adaptation stops after the optimizer's checks. Standalone video inspection, export comparison and the blind study can run independently.

## 1. Color and camera contract

### Signals and units

Let $r$ be decoded RGB in the verified input encoding, $x$ be display RGB, and $\mathbf 1=(1,1,1)$. All algebra below is componentwise unless a dot product, norm or reduction is shown. The engine uses normalized values and the following two summaries.

$$
Y'(x)=0.2126R'+0.7152G'+0.0722B',\qquad
C(x)=\max(x)-\min(x).
$$

The coefficients follow [ITU-R BT.709](https://www.itu.int/rec/R-REC-BT.709/en). $Y'$ is a weighted **encoded** signal. $C$ is RGB channel spread. Neither is a physical light measurement. HSV saturation and perceptual Lab chroma are distinct quantities. For example, $x=(0.8,0.4,0.2)$ gives $Y'=0.4706$, $C=0.6$ and HSV saturation $0.75$.

The working interpretation is BT.709 primaries with a display gamma of 2.4. The signed power $\operatorname{sign}(x)|x|^{2.4}$ is used before conversion to XYZ and Lab in the fingerprint code. This display convention does not implement a camera's scene-linear inverse or the full BT.709 camera transfer function. A midpoint adjustment of 0.02 means two hundredths of normalized display code. It cannot be reported as two hundredths of a stop.

### Determining the input

[Camera resolution](color_engine/profiler.py) calls the technical colorist's [capture analysis](.agents/skills/technical-colorist/scripts/advisor.py). The input decision uses the recording's metadata, camera identifiers, declared profile and compatible library entries. FFprobe's primaries, transfer, matrix, range and pixel format are separate evidence. A model code such as `PP-041` alone cannot select a recording curve. **D-Log, D-Log M and D-Log 2 are distinct inputs.** Missing or contradictory evidence requires inspection.

| Verified input and LUT role | Processing rule |
|---|---|
| Display Rec.709 plus creative LUT | Use identity for the technical transform |
| Known Log plus creative LUT | Apply the matching technical transform once, then work in display RGB |
| Known Log plus combined conversion and look | Feed camera RGB directly to the combined table. Evaluate the matching technical LUT in parallel for comparison and mixing |
| Unknown role, incompatible camera or unsupported adaptation permission | Exclude from automatic adaptation |

The [compatibility checks](color_engine/optimizer.py) and [independent replay checks](quality_engine/artistic.py) also guard community conversions. For the Codebater path the validator requires a matching full-range recording and documented DJI baseline. A creative-only LUT expects display RGB. Applying a combined conversion after the camera transform would feed it values from the wrong domain.

The generated `grade.cube` is source-specific. A Log-input bake already includes its conversion. In Resolve, verify the signal entering the LUT node and avoid an additional upstream transform that performs the same conversion. The [grading walkthrough](docs/color-engine.md) covers practical use.

## 2. LUT representation and interpolation

The [cube reader](.agents/skills/technical-colorist/scripts/cube.py) accepts standalone 3D tables of size $2\le N\le129$, including 17, 33 and 65. It checks finite values, increasing per-channel domains and exactly $N^3$ RGB rows. Unsupported directives, including unimplemented 1D shapers, fail parsing. Red changes fastest in the file. The internal array is indexed as `[blue, green, red, output_channel]` and is transposed for OpenColorIO.

For domain endpoints $l,h$, [Table](color_engine/core.py) evaluates normalized lattice coordinates

$$
u=(N-1)\operatorname{clip}\left(\frac{r-l}{h-l},0,1\right).
$$

Coordinates beyond the domain extend the nearest boundary. Output nodes can retain legitimate excursions. The production grading path requires a unit domain. The analyzer can inspect other declared domains. A 65³ LUT contains 274,625 RGB triples. Grid density controls approximation of a color transform. It does not define frame resolution or bit depth. The [grading CLI](color_engine/cli.py) chooses 65 when the longer dimension is at least 3840, otherwise at least 33 with the input table sizes considered.

### Two interpolation rules

In a cell, let $f$ denote fractional coordinates, with the last cell using fraction one at the upper endpoint. Write $V_{ijk}$ for a corner's RGB output. Trilinear interpolation sums all eight corners with separable weights, using $w_0(t)=1-t$ and $w_1(t)=t$.

$$
F(f)=\sum_{i,j,k\in\{0,1\}}w_i(f_R)w_j(f_G)w_k(f_B)V_{ijk}.
$$

The default tetrahedral method orders the fractions and selects four vertices. For $f_R\ge f_G\ge f_B$,

$$
F(f)=(1-f_R)V_{000}+(f_R-f_G)V_{100}+(f_G-f_B)V_{110}+f_B V_{111}.
$$

The other five orders permute the axes. At $(0.70,0.40,0.10)$ the weights are $(0.30,0.30,0.30,0.10)$. Their sum is one. An identity cube returns the input. A channel-order bug can still preserve gray, so neutral ramps alone are inadequate tests.

[Independent interpolation verification](color_engine/fingerprint.py) compares OpenColorIO with Colour Science at 2,048 pseudorandom points using seed 41. The maximum absolute discrepancy must be at most $2\times10^{-5}\max(1,\max|F_{\mathrm{reference}}|)$. Agreement checks implementation consistency. A correctly interpolated LUT can still be incompatible with a camera.

### Registry and equivalence

The [registry](color_engine/registry.py) stores metadata and fingerprints in SQLite. SHA-256 identifies file content. The fingerprint cache also keys on analyzer version, interpolation, baseline digest, input, output and notes. Within groups keyed by input, input gamut, output and model, a 13³ sample grid identifies likely duplicate transformations. A pair qualifies if maximum absolute error is below 0.00002, or if RMS error is below 0.002 **and** maximum error is below 0.04. Matching names in the recognized community pack also group size variants. This last rule is a catalog convention. Sparse sampling can miss narrow differences and the grouping is not a proof of mathematical equivalence.

## 3. Measuring and designing a look

### Fingerprint

The [fingerprint engine](color_engine/fingerprint.py) measures a transformation on fixed probes so its description is independent of any particular picture. For a creative LUT, the comparison is generally against identity in display RGB. For a combined look, use a verified technical baseline on the same inputs. Without a defensible reference, describe normalized coordinates and avoid attributing the response to artistic choices.

| Probe | Measurement | Interpretation and limits |
|---|---|---|
| 257 neutral levels plus dense endpoint samples | Black, midpoint, white, tone curve, slope, curvature, flat fraction | A flat highlight segment can reflect intentional roll-off or clipping |
| Channel ramps and 24 hues × 3 saturations × 3 values | Circular hue shifts, saturation response, neutral tint and split tone | Low saturation makes hue unstable |
| 11³ RGB grid and boundary points | Output excursions and boundary chroma | Sampled excursions do not establish visible clipping |
| 5³ interior points | Local Jacobian and cross-channel coupling | Large sensitivities can amplify small input differences |
| ColorChecker 2005 patches | Lab differences and two representative skin-color patches | Synthetic references do not identify people in footage |

For the neutral response $g(t)=Y'(F(t\mathbf 1))$, slope estimates local code contrast and curvature describes changes in that contrast. The code uses numerical gradients with spacing $1/256$. It counts steps below $-1/1023$ and treats absolute steps below $10^{-6}$ as flat. These counts distinguish reversals from shallow roll-off, without prescribing one preferred tone curve.

For input direction $e_j$ the finite-difference sensitivity is

$$
J_{ij}(x)\approx\frac{F_i(x+\epsilon e_j)-F_i(x-\epsilon e_j)}{2\epsilon},
\qquad \epsilon=1/1024.
$$

The sampled array stores input direction before output channel. A nonzero red response to a green perturbation measures channel coupling. It can be intentional. At hue wraparound a change from 358° to 2° is +4° under the shortest circular difference. The analyzer uses hue only when both saturations exceed 0.025.

For comparable display outputs, the project uses Colour Science's CIEDE2000 calculation. The [Sharma, Wu and Dalal implementation notes and test data](https://www.hajim.rochester.edu/ece/sites/gsharma/ciede2000/) explain the perceptual weighting and hue discontinuities. A measured difference is relative to the specified reference. No chart captured under a known illuminant means no claim of scene color accuracy.

### Original looks and recommendations

The [parametric designer](color_engine/designer.py) builds a scalar tone from contrast and midpoint using $4Y'(1-Y')$, then applies lift and shoulder. Saturation scales the residual around gray. Warmth and split-tone vectors add color with luminance-dependent weights. At a gamut boundary, the designer scales the chromatic residual toward the neutral axis until it fits the available headroom. This construction differs from adapting a third-party cube, whose nodes remain immutable.

[Look ranking](color_engine/review.py) filters compatible entries and evaluates the unmodified looks on sampled pixels. Its heuristic loss is $2c+wd+0.25s+v$, where $c$ is the fraction of near-boundary channel values, $d$ is absolute median luma shift, $s$ is absolute mean spread change and $v$ is the standard deviation of frame-average luma shifts. The weight $w$ is 2 when technical median luma is below 0.23 and 1 otherwise. The score is $100e^{-\mathrm{loss}}$ plus five points per matched tag, capped at two tags. A perfect numeric match with two tags scores 110. This is a sorting key, not a percentage or a validated preference prediction.

## 4. Sampling and footage statistics

The sampling strategy depends on the question. One sample set should not silently stand in for another.

| Purpose | Selection and reduction |
|---|---|
| [Color profiling](color_engine/profiler.py) | Quick 6, balanced 16, detailed 40, adaptive starts at 16. Uniform times include the endpoints of the usable interval. Optional shot midpoints and adaptive additions are capped at 100 |
| Profile statistics | FFmpeg RGB48 previews fit within 480 × 480. Up to 2,048 evenly indexed pixels per frame contribute to pooled distributions |
| Optimizer | At most 24 profiled times, 384 evenly indexed pixels per time. Every third selected frame goes to the optimizer holdout |
| [Independent color screening](quality_engine/color.py) | Uniform bin midpoints. Quick defaults to 4, professional to 12. Full sampled images support spatially local measurements |
| [Closed-loop comparison](color_engine/loop.py) | Up to 12 additional requested times, separated from profiling and one another. Alternate them into selection and final groups. Sample up to 2,048 pixels per time with seed 409 |
| Native artifact and temporal checks | Unscaled crops for fine structure. A separate original-cadence low-resolution scan for changes over time |

Adaptive profiling adds midpoints where adjacent sampled medians differ by more than 0.08 and the interval exceeds two frame periods. This is a single refinement pass. Brief events between samples can still be missed. Time selection by a nominal frame rate is less reliable on variable-frame-rate material. The strict closed loop checks cadence before using independent samples.

### From measurements to advice

The profiler reports P1, P5, P10, P25, P50, P75, P90, P95 and P99 of $Y'$. It builds 64-bin histograms for luma, the RGB channels, spread and hue. Hue samples require $C>0.05$. Up to six RGB clusters use k-means++ initialization with seed 19. They summarize common colors, without semantic scene labels.

For a potential neutral region, the profiler selects $C<0.085$ and $0.18<Y'<0.8$. Let $n$ be the selected channel-wise median vector. The cast estimate is $n-\mathrm{mean}(n)\mathbf 1$. If no pixels qualify, the estimate is unavailable. With selected fraction $f$ and frame count $N_f$, the evidence weight is

$$
q_{\mathrm{neutral}}=\min(1,f/0.2)\min(1,N_f/6).
$$

A gray wall and a warm wall can produce different estimates under the same light. A narrow cast estimate cannot recover color temperature, actual white balance settings or ISO. Read recorded parameters from metadata where present. Treat darkness, illumination changes and possible noise as observations with ambiguous causes.

The profiler suppresses its midpoint suggestion when median frame brightness is below 0.23, the standard deviation of frame medians exceeds 0.13, mean spread exceeds 0.32, or the largest absolute cast component exceeds 0.022. Otherwise it proposes $0.30(0.42-\mathrm{median\ brightness})$ bounded to ±0.055. **The profiler, optimizer and validator use different rules.** Sharing a single target between all three would let an optimizer validate itself.

## 5. The adaptive transform

[Pipeline implementation](color_engine/pipeline.py) · [Optimizer configuration](color_engine/optimizer.py)

Let $T$ be the verified technical conversion, $L$ the original creative look, $K$ a combined camera-and-look table, $P$ the technical adjustment and $Q$ the output refinement. Define $M_\alpha(a,b)=a+\alpha(b-a)$ and $\alpha=1+p_{\mathrm{intensity}}$.

**Creative-only path**

$$
x=P(T(r)),\qquad F_\theta(r)=Q(M_\alpha(x,L(x))).
$$

**Combined path**

$$
F_\theta(r)=Q(P(M_\alpha(T(r),K(r)))).
$$

```mermaid
flowchart LR
    R[Camera RGB] --> T[Technical baseline]
    R --> K[Combined LUT]
    T --> M[Mix in display RGB]
    K --> M
    M --> P[Correction]
    P --> Q[Refinement]
```

In the combined path the baseline supplies a mixing endpoint. The combined LUT gets the original camera signal. This avoids a second conversion and does not require inverting a many-to-one transform.

### Twelve bounded parameters

All parameters default to zero. The full limits below apply before mode scaling. The saturation and intensity entries are offsets around unity.

| Parameter | Hard interval | Effect |
|---|---:|---|
| `mid` | −0.060 to 0.060 | Shift strongest near middle gray |
| `red`, `blue` | −0.032 to 0.032 each | Relative channel gains |
| `tint` | −0.020 to 0.020 | Green gain against red and blue |
| `highlights` | 0 to 0.085 | Reduce the bright end |
| `shadows` | 0 to 0.050 | Lift the dark end |
| `contrast` | −0.090 to 0.090 | Change the slope around 0.5 |
| `intensity` | −0.18 to 0 | Retain 82–100% of the LUT at full bounds |
| `compression` | 0 to 0.12 | Reduce high spread selectively |
| `saturation` | −0.09 to 0.09 | Scale deviation from gray |
| `black` | 0 to 0.018 | Lift output black |
| `white` | −0.024 to 0 | Lower output white |

For $y=Y'(x)$, let $B=4y(1-y)$ and define the gain vector using the red, blue and tint offsets $r_g,b_g,t$.

$$
g=(1+r_g-t/2,\ 1+t,\ 1+b_g-t/2)^{1/2.4}.
$$

$$
P(x)=x\odot g+
\left[B(m+c(y-0.5))+s(1-y)^5-hy^5\right]\mathbf 1.
$$

Here $m,c,s,h$ are midpoint, contrast, shadow and highlight offsets. The gain exponent implements a display-linear gain under the assumed power law. The additive terms operate on code values. In $Q$, recalculate $y$ on its own input, then set

$$
a=1+p_{\mathrm{sat}}-4p_{\mathrm{comp}}\max(0,C(x)-0.55)^2,
$$

$$
Q(x)=p_{\mathrm{black}}\mathbf 1+
(1+p_{\mathrm{white}}-p_{\mathrm{black}})
\left[y\mathbf 1+a(x-y\mathbf 1)\right].
$$

**Worked example.** For a neutral $x=(0.5,0.5,0.5)$ and only `mid=0.02` active, $B=1$ and $P(x)=(0.52,0.52,0.52)$. If the creative LUT returns $(0.60,0.50,0.44)$ and the intensity offset is −0.10, the mix is $(0.592,0.502,0.448)$. With no refinement this is the output. The 90% intensity retains most of the warm bias. The unadjusted technical input and the corrected mixing endpoint are different objects.

## 6. The ten-term objective

[Objective and search](color_engine/optimizer.py) · [Parameter definitions](color_engine/pipeline.py)

The optimizer searches a low-dimensional box. Searching 12 offsets instead of 823,875 individual channel entries in a 65³ cube keeps the problem interpretable and the transformation shared across the clip. A single LUT has no information about location, motion, depth or time. It cannot recover clipped sensor data, isolate a face from a background of the same color or independently compensate two conflicting shots.

$$
\theta^*\approx\underset{\theta\in\Omega}{\arg\min}
\sum_{i=1}^{10} w_i L_i(\theta).
$$

### Targets and protection

Let $m_T$ be the pooled technical median and $m_O$ the original-look median. For unprotected footage the target preserves the original look's existing tonal displacement.

$$
\tau=m_O+\operatorname{clip}
\left(0.32[\operatorname{clip}(m_T,0.36,0.59)-m_T],-0.04,0.04\right).
$$

For $m_T=0.28$ and $m_O=0.24$, the shift is $0.32(0.36-0.28)=0.0256$ and the target is 0.2656. In a protected shot the target stays at 0.24. An optional shot-matching anchor replaces the shift with the difference from the anchor median, limited to ±0.05, and adds a chroma term. Matching requires the same look identifier.

The optimizer protects a clip when explicitly requested, when $m_T<0.23$, when mean technical spread exceeds 0.29, when the standard deviation of frame medians exceeds 0.14, or when the median neutral vector has spread above 0.045. Here neutral candidates require $C<0.07$ and $0.22<Y'<0.72$. The optimizer's balance weight is $q=\min(1,f/0.15)$. Protection or $q<0.25$ fixes red, blue and tint offsets at zero. Protection still permits some changes through other parameters.

### Exact loss definitions

Let $E(z)=\mathrm{mean}(z^2)$ over the elements supplied, $[z]_+=\max(z,0)$, $X$ be candidate RGB on footage, $O$ the original grade, and $p_j(X)$ the $j$th percentile of its luma. Define $S(X)=p_{10}(X)-p_1(X)$ and $H(X)=p_{99}(X)-p_{90}(X)$. Let $\Delta$ denote adjacent differences in the specified order. Normalizing constants are engineering scales, not estimated standard errors.

| Loss | Default weight | Calculation |
|---|---:|---|
| Clipping | 2.00 | $E([\,\lvert X-0.5\rvert-0.49\,]_+/0.04)+E([\,\lvert X-0.5\rvert-0.5\,]_+/0.015)$ |
| Exposure | 1.00 | $((p_{50}(X)-\tau)/0.05)^2$. Unprotected anchor matching adds $0.25((\mathrm{mean}(C(X))-C_{\mathrm{anchor}})/0.08)^2$ |
| Balance | 0.40 | $qE((u-\mathrm{mean}(u)\mathbf 1)/0.04)$ for mean corrected technical neutral RGB $u$. Zero without neutrals or when protected |
| Highlights | 0.50 | $([H(O)-H(X)]_+/0.03)^2$ |
| Shadows | 0.50 | $([S(O)-S(X)]_+/0.03)^2$ |
| Skin patches | 0.60 | $q_s E((A_{\mathrm{skin}}-A^0_{\mathrm{skin}})/0.03)$ on two chart patches. User confidence $q_s$ defaults to zero. Disabled on combined looks |
| Style | 2.00 | $(D_{\mathrm{isolated}}/0.025)^2+0.08(D_{\mathrm{full}}/0.04)^2$ |
| Temporal | 0.40 | $E((\Delta\bar Y'_X-\Delta\bar Y'_O)/0.02)$ using ordered frame means. Zero if no differences exist |
| Adjustment | 0.12 | $E(\theta_j/r_j)$ with $r_j$ the largest absolute hard endpoint for parameter $j$ |
| Smoothness | 0.25 | $E(\Delta^2(A-A^0)_{\mathrm{gray}}/0.005)$ on the first 33 neutral probes |

The balance term evaluates the correction function on technical neutrals, including when a combined pipeline places the actual correction after mixing. This is a proxy. The temporal term compares changes at sampled times. It is not motion compensated and does not replace a full-cadence flicker detector.

**Numerical check.** If original highlight width is 0.12 and candidate width is 0.09, the weighted highlight contribution is $0.5(0.03/0.03)^2=0.5$. Expanding the width from 0.12 to 0.15 contributes zero. This one-sided penalty prevents an incentive to invent contrast indefinitely.

### Distance used during optimization

Let $A,A^0$ denote candidate and original probe outputs. Use $d=A-A^0$, let $n$ be its first 33 neutral rows, and let $\tilde n$ subtract each row's channel mean. The distance is

$$
D=\sqrt{E(d)+E(\tilde n)+E(5\Delta n)+0.25E(\Delta d)+E(C(A)-C(A^0))}.
$$

The [optimizer probes](color_engine/fingerprint.py) concatenate 33 grays, 72 subsampled wheel values, a 4³ lattice and 24 chart patches. The $\Delta d$ term depends on this concatenation order, including boundaries between probe families. It is a heuristic regularizer, not a derivative over a perceptually uniform space. The isolated pass omits $P$ to measure creative changes. The full pass includes $P$ and the input transform. A third comparison checks resampled candidate and original tables.

### Search and fallback

| Mode | Fraction of hard bounds | Default style limit |
|---|---:|---:|
| Original | 0 | 0 |
| Faithful | 0.50 | 0.013 |
| Balanced | 0.75 | 0.025 |
| Adaptive | 1 | 0.040 |
| Custom | 1 before overrides | 0.025 |

[SciPy L-BFGS-B](https://docs.scipy.org/doc/scipy/reference/optimize.minimize-lbfgsb.html) starts from zero. The implementation sets `maxiter=25`, `maxfun=380`, `eps=0.0002` and `ftol=1e-8`. Percentiles, clipping and interpolation boundaries make the objective only piecewise smooth. The output is a proposal with no global optimum guarantee.

```text
Build the original transformation and its sampled LUT.
Return it immediately for original mode or insufficient training/holdout data.
Search bounded offsets on training data.
Try 100%, 75%, 50%, 25% and 12.5% of the proposed step.
Choose the lowest training loss among feasible steps if available.
Bake the candidate and measure it on the optimizer holdout.
Check finite output, style distances, training loss, holdout loss and clipping.
Retain the original grid whenever a gate fails.
```

Both training and holdout loss reductions must individually exceed $\max(0.0001,0.02L_{\mathrm{before}})$ by default. The relative minimum is configurable. The holdout clipping **loss term** may not increase by more than 0.002. This quantity differs from the validator's clipped-pixel fraction. With an initial loss of 0.50 the required gain is strictly greater than 0.01. A candidate at 0.49 is on the boundary and fails the mathematical rule.

Inspect `adaptation.json` for proposed versus applied offsets, the search message and all loss terms. A successful batch item can represent a fallback. The fallback preserves the original pipeline sampled onto the chosen grid, which can differ slightly from evaluating the continuous composition directly.

## 7. Independent artistic preservation

[Signature comparison](quality_engine/style.py) · [Recipe verification](quality_engine/artistic.py) · [Configured limits](.agents/skills/video-quality-validator/configs/artistic.json)

The validator asks how far the isolated creative response moved. A warm sunset LUT can deliberately tint neutrals. The relevant error is the **change in that tint relative to the original look**, rather than its distance from neutral gray.

1. Resolve the recording, original look and technical baseline. Check identity, camera domain, LUT role, recipe version, grid size, file digest and applied parameter bounds. Legacy filename-only associations are weaker than a current source fingerprint.
2. Rebuild the transformation at every stored node. The maximum absolute RGB residual must be below 0.000002. An arbitrary cube without its recipe cannot uniquely reveal which changes were technical.
3. Evaluate 129 neutral values, 216 hue-wheel values offset by half a sector and +0.035 in HSV value, 1,024 off-grid samples from seed 1807 and the 24 chart patches. This is a separate probe design. Some neutral and chart samples overlap the optimizer's set.
4. For a combined look, map chart targets to their nearest display outputs on a 65³ lattice transformed through the verified technical baseline. Use the corresponding raw inputs for both branches. This is an approximate inverse. If either skin-patch distance exceeds 0.05 in RGB, its evidence is unreliable.
5. Compare the original and adapted look with correction omitted. Separately compare the full transform, the transform without correction and the exported cube. An otherwise preserved result becomes inconclusive if P95 bake error exceeds 2 CIEDE2000 units.

For ramp luma $g_i$ at levels $i/128$, the local contrast proxy is $4(g_{80}-g_{48})$ and the upper-end slope proxy is $8(g_{128}-g_{112})$. Define tint as RGB minus its luma replicated across channels. The split-tone vector is tint at index 112 minus tint at 16. Across the wheel, separation is Euclidean RGB distance to the preceding hue at equal saturation and value. A hue difference is usable only when both HSV saturations exceed 0.06.

| Change assessed | Default upper limit | Unit |
|---|---:|---|
| Black, shadow mean, highlight mean | 0.015, 0.018, 0.018 | Normalized luma |
| Contrast and upper-end slope | 0.08, 0.10 | Slope difference |
| Maximum tone, tint and split-tone change | 0.025, 0.012, 0.015 | Normalized signal |
| P95 neutral difference and maximum skin-patch difference | 2.0, 2.5 | CIEDE2000 |
| P95 hue shift and worst sector median | 4 | Degrees |
| P95 saturation change and worst sector median | 0.045 | HSV saturation |
| P95 separation difference | 0.02 | RGB distance |
| Increased gamut excursion | 0.01 | Fraction of probes moving outward by more than 1/1023 |
| P99 absolute component change | 0.035 | Normalized RGB |

A global percentile can hide a large change to a narrow range of greens. The sector check catches some such cases. A monochrome output can make hue unavailable. Missing hue evidence must never be reported as a measured zero. A preserved mathematical signature cannot establish whether the creator intended the result on this particular scene.

## 8. Independent selection and bounded feedback

[Independent acceptance rules](quality_engine/acceptance.py) · [Loop controller](color_engine/loop.py) · [Decision policy](.agents/skills/video-quality-validator/references/validation-policy.md)

The optional `--closed-loop` path requires a successful source decode and reliable frame accounting. It checks constant timing, duration, bit depth, matrix and range evidence, missing timestamps and audio/video endpoint differences. Endpoint errors above 0.1 seconds require review. An unreadable source blocks LUT generation. A profile conflict must be resolved first.

The validator never substitutes the optimizer's training loss for evidence. It compares the technical baseline $T$, baked original $O$ and baked candidate $X$ on the **same sampled RGB inputs**. This is procedural independence. The systems share decoding, color transforms, source imagery and some probes. Temporal correlation means different timestamps are not necessarily statistically independent observations.

### Gain on one frame

Let $m_T,m_O,m_X$ be the three luma medians and $d=m_X-m_O$. The requested displacement is $u=\operatorname{clip}(m_T,0.32,0.68)-m_T$, or zero on protected frames. Here protection includes manual protection, $m_T<0.23$, mean technical spread above 0.29, or a neutral median spread above 0.04 with more than 10% eligible pixels.

Let $c(Z)$ be the fraction of pixels with **any** channel at or below 0.001 or at or above 0.999. Using the two tail widths from section 6,

$$
G_{\mathrm{tone}}=|u|-|u-d|,
$$

$$
G_{\mathrm{clip}}=\min\left(c(O)-c(X),[S(X)-S(O)]_+ + [H(X)-H(O)]_+,0.02\right),
$$

$$
G=G_{\mathrm{tone}}+G_{\mathrm{clip}}.
$$

A positive gain for reduced clipping requires an accompanying increase in tail spread. This cap is deliberately conservative. It does not demonstrate that lost image information was restored. An increase in clipping still yields a penalty.

**Counterexample.** Suppose 8% of the original pixels are at the black boundary. An offset moves them just above the boundary, leaving 1% clipped. Both tails are unchanged. The raw reduction is 0.07, yet the credited reduction is $\min(0.07,0,0.02)=0$. If the frame is protected and its median also rises by 0.01, the total gain is −0.01.

### A veto takes priority over an average

| Per-frame or sequence check | Reject when the increase or change exceeds |
|---|---:|
| Clipped pixel fraction | 0.002 |
| Fraction outside $[-1/1023,1+1/1023]$ | 0.001 |
| Loss of either tail width | 0.012 |
| Absolute median shift | 0.055, or 0.012 under protection |
| Absolute mean spread change | 0.04 |
| Largest adjacent difference in candidate-minus-original mean luma | 0.025 |

Each selection or final group requires at least three frames. With no veto, mean gain below −0.005 rejects. Mean gain below 0.005 or positive gain on fewer than 60% of frames requires human review. A passing group with any gain below −0.002 carries a warning. For six frames, at least four must improve. A high mean driven by one exceptional frame cannot satisfy this rule.

### What a retry may change

```text
Reserve separate selection and final times outside all profiling times.
For each permitted attempt, within the soft start deadline
    Optimize and serialize the candidate.
    Stop if the original is retained or the result cannot be verified.
    Check recipe and isolated style before assessing footage gain.
    Track the highest-gain eligible candidate seen so far.
    Stop on a clean pass or a repeated transformation.
    Otherwise narrow relevant parameter bounds and adjust optimizer weights.
If no candidate qualifies, keep the original.
Evaluate the selected candidate once on the final times.
If it fails, keep the original. Never tune against this final result.
```

The default is at most five proposals with a 300-second soft budget to start trials. Profiling precedes this timer. Checks, a running trial and final verification can extend elapsed time. Gamut or saturation problems narrow saturation and compression and multiply clipping weight by 1.5. Lighting, clipping or temporal problems narrow correction parameters and double adjustment weight. Other failures narrow creative refinement and double style weight. Adjusted weights are capped at 100. The validator's own acceptance thresholds remain fixed.

The first clean pass ends the search, so the result is the best eligible candidate **seen**, with no exhaustive optimality claim. `REOPTIMIZE` is a feedback action. Final dispositions include `ACCEPT`, `ACCEPT_WITH_WARNINGS`, `REJECT` and `HUMAN_REVIEW_REQUIRED`. Inspect `validation_decision.json` for attempt history, sample membership, evidence and selected hashes. The closed loop validates a virtual grade. It does not inspect a rendered delivery.

## 9. Technical, spatial and temporal evidence

[Integrity](quality_engine/integrity.py) · [Color measurements](quality_engine/color.py) · [Native crops](quality_engine/spatial.py) · [Temporal scan](quality_engine/temporal.py) · [Reporting](quality_engine/report.py)

### Technical contract

FFprobe supplies coded dimensions, aspect ratio, orientation, codec, sample format, depth, chroma sampling, declared color representation, frame rate, duration and audio layout. Professional mode decodes and audits stream timestamps. The expected specification can declare permitted edits and required properties. A trimmed clip may legitimately have fewer frames. A higher bitrate does not establish preserved detail. Matching audio endpoints cannot prove lip synchronization.

Quick mode omits the full decode and leaves the result for review. The standalone technical decision gives critical failures priority. Comparisons and standalone LUT-signature checks require interpretation even if the measured facts look favorable. Missing optional metrics retain an unavailable status.

### Exposure and color

The screen reports effective range $P_{99}-P_1$, midtone contrast $P_{75}-P_{25}$ and tail widths $P_5-P_1$ and $P_{99}-P_{95}$. These narrower tails differ from the optimizer's P10 and P90 definitions. Local contrast is the RMS of luma minus a Gaussian-smoothed copy with sigma two sampled pixels. Near-white and near-black checks use **luma** above 0.99 and below 0.01 respectively. A saturated red channel can clip while the luma remains far from white.

### Spatial and temporal review cues

At up to the configured number of midpoints the professional screen inspects up to three unscaled coded-image crops of at most 256 × 256. It places them at 50%, 15% and 85% of available travel with alignment to the sampling grid. This bounds memory while retaining native edge structure. A defect outside those windows can be missed.

| Cue | Measurement | Plausible alternative explanation |
|---|---|---|
| Detail and softness | Luma Laplacian variance relative to Sobel energy | Out-of-focus backgrounds or low texture |
| Noise | Median absolute residual in smooth midtones | Intended grain |
| Blocking | Recurring 8- and 16-pixel boundary strength relative to off-grid differences | Repeated architectural patterns |
| Banding | Flat shoulders around moderate steps in locally monotone runs | Flat graphics or quantized source art |
| Halo | Opposite derivative near a strong isolated edge | A physical edge with a contrasting outline |
| Flicker | Coherent alternating brightness or color swings | Stage lighting or moving reflections |
| Freeze or duplication | Near-identical frames bracketed by movement | A deliberate hold |
| Black interval | Abrupt dark entry and bright recovery | Intentional edit |

The temporal scan streams 160 × 90 samples at original cadence. Phase correlation estimates global translation. The overlap supplies tile-level changes. Likely cuts reset running detectors. Four alternating coherent swings support a pulse cue. The default freeze duration is 0.4 seconds. Static scenes and terminal holds provide weaker evidence. Global translation cannot compensate general parallax, zoom, occlusion or independently moving subjects.

The [batch controller](quality_engine/batch.py) orders work by status, critical count, warning count, outlier count and filename. With at least four usable clips it flags a metric when its distance from the group median exceeds $\max(0.10,4.5\,\mathrm{MAD})$, where MAD is the median absolute deviation. The screened fields are median luma, mean spread, near-white and near-black fractions. Outlier flags help prioritize review without changing technical acceptance. A night scene among daytime shots can be an entirely appropriate outlier.

## 10. Matched export measurement

[Alignment](quality_engine/alignment.py) · [Encoding measurements](quality_engine/encoding.py) · [FFmpeg filter documentation](https://ffmpeg.org/ffmpeg-filters.html)

**Never evaluate an intentional Log-to-display grade as compression damage.** Reference metrics require user confirmation of identical edit and grading decisions via `validate-export --same-grade`. The reference should be a high-quality master of the intended final image. A fabricated reference, an unrelated frame or a different look invalidates the interpretation.

The implemented path requires measured display Rec.709 on both inputs, tagged limited-range BT.709 SDR and matching planar 4:2:0 pixel formats, either 8-bit or 10-bit little-endian. It checks geometry, rotation, sample aspect ratio, frame count, field order and timing. FPS difference must be at most 0.001 and duration difference at most one tenth of a frame. The relative presentation-time discrepancy at each frame must be at most $\min(0.002,0.1/\mathrm{fps})$ seconds. Compact color and structure descriptors guard against mismatched content and better adjacent-frame matches. These checks can reject a severely degraded but otherwise aligned export. Unavailable alignment is an explanation to inspect, never a zero quality score.

| Metric | Use and pooling |
|---|---|
| PSNR | FFmpeg average over planes, pooled in normalized error power. Higher means lower reconstruction error |
| [SSIM](https://www.cns.nyu.edu/~lcv/ssim/) | Structural similarity using FFmpeg All. Higher is better for the aligned reference |
| MS-SSIM | Multiscale structural similarity using the libvmaf float feature when available |
| [VMAF](https://github.com/Netflix/vmaf) | Learned reference-based quality estimate. The implementation selects the 4K model at long edge 3840 or greater |
| [CAMBI](https://github.com/Netflix/vmaf/blob/master/resource/doc/cambi.md) | Candidate banding indicator. Higher is worse. A high value alone cannot locate the source of banding |

For frame PSNR values $p_i$ in decibels the pooled value is

$$
-10\log_{10}\left(\frac{1}{N}\sum_i 10^{-p_i/10}\right).
$$

Frames at 30 dB and 40 dB yield about 32.60 dB after pooling. The arithmetic average of 35 dB understates the contribution of the worse frame. Exact identity has zero error and infinite PSNR. Other metrics use arithmetic means. Review P05 for similarity scores and P95 for CAMBI. Consecutive threshold crossings form intervals with exclusive end times. The report retains the worst 50 per metric and records omissions. Full scored-frame data remain in `encoding_frames.csv`.

The [professional configuration](.agents/skills/video-quality-validator/configs/professional.json) uses review thresholds of 32 dB PSNR, 0.94 SSIM, 0.96 MS-SSIM, 80 VMAF and 5 CAMBI. These values are triage settings. The current matched path does not validate HDR or a change of frame geometry using these metrics.

## 11. Optional perceptual models

[Vision adapter](quality_engine/ai.py) · [Native sampler](quality_engine/perceptual.py) · [PyTorch worker](quality_engine/model_worker.py) · [Installation and usage terms](docs/local-vqa.md)

No-reference models estimate attributes learned from particular datasets. The system reports the outputs separately. Neither the optimizer nor the technical validator consumes them as rewards, vetoes or calibrated probabilities. In `validate-lut` they see the technically converted **source**. Use `compare` on two rendered videos for separate observations about the actual grades.

| Model and scientific basis | Local implementation | Interpretation |
|---|---|---|
| [Apple Vision aesthetics](https://developer.apple.com/documentation/vision/imageaestheticsscoresobservation/overallscore) | Revision 1, up to 12 existing display samples within 480 × 480, sequential inference, raw scores and utility flags | Median image preference on −1 to 1. Automatic scheduling does not identify the hardware unit |
| [DOVER](https://arxiv.org/abs/2211.04894) | Separate Swin Transformer technical and ConvNeXt aesthetic branches. Three 32-frame windows at stride two, plus 32 distributed aesthetic frames | Separate raw means for technical and aesthetic response. Requires at least 192 constant-rate frames here |
| [FAST-VQA](https://arxiv.org/abs/2207.02595) | FAST-VQA-B with a 3D Swin backbone. Four centered 32-frame windows at stride one | Raw video estimate. Requires at least 32 constant-rate frames. Windows can overlap |
| [MUSIQ](https://arxiv.org/abs/2108.05997) | Multiscale image transformer with KonIQ-10k weights. Up to four existing display previews | Mean of image observations. Small native defects and temporal behavior can be missed |

For video technical windows, the sampler partitions the frame into a 7 × 7 grid. One seeded 32 × 32 native patch per cell is fixed through the window. The mosaic is 224 × 224, retaining local detail while discarding much of the scene. The DOVER aesthetic view instead area-resizes the whole image before display transformation. Both video branches use model-specific RGB normalization after 8-bit preview quantization. This quantization is confined to inference and has no effect on the saved LUT or source pixels.

The tested DOVER technical branch and FAST-VQA-B share **all 197 corresponding weight tensors** after key mapping. Different samples explain why the two estimates can differ. Counting them as independent votes would double-count a learned response. Compare each model with itself under the same sampling and preprocessing. The study does not fit a model ensemble.

The launcher verifies the checkpoint digest before the isolated worker loads the weights. It processes models in separate sequential processes with CPU or Apple MPS selection. The system reports unavailable inputs and failed inference explicitly. The external integrations are intended for noncommercial evaluation subject to the [upstream terms](docs/local-vqa.md). No checkpoint redistribution or commercial clearance is implied.

## 12. Blind preference calibration

[Study implementation](color_engine/study.py) · [Offline ballot](color_engine/study.html) · [Review instructions](README.md#phase-8-blind-preference-study)

The pilot measures whether a **fixed choice of grading mode** predicts a person's preferences on new clips. It does not learn neural weights, color curves or per-scene preference rules. Five conditions are evaluated on the same inputs.

| Condition | Meaning |
|---|---|
| Technical | Verified display conversion only |
| Original | Selected look with zero adaptive offsets |
| Faithful, balanced, adaptive | Each mode's optimizer output, including its original-look fallback |

```mermaid
flowchart LR
    A[Disjoint original clips] --> C[Calibration group]
    A --> E[Evaluation group]
    C --> V[Blinded choices or skip]
    V --> L[Freeze one mode]
    L --> U[Unlock evaluation ballot]
    E --> U
    U --> H[Held-out human choices]
    H --> S[Score once against three predictions]
```

The study rejects duplicate content hashes. It cannot recognize every alternate encode or trimmed copy. Group related takes by session and scene before running it. The reviewer should stay out of the unblinded metrics files until both ballots are complete.

For each clip, the engine samples up to six additional times away from profiling. Three of these times supply displayed stills. It hashes the three clipped 16-bit RGB preview arrays together. Modes producing exactly the same preview set share one option. Option order is shuffled deterministically using the source digest. Equal previews do not prove equal transforms on all colors or at every instant.

The machine prediction chooses the highest-gain adaptive mode passing both isolated style and sampled acceptance checks. Otherwise it predicts the original look. This experiment compares in-memory transformations. It does not run the five-attempt closed loop or the complete delivery audit for each condition.

### What is learned

For reviewed calibration clip $i$, let $W_i$ be the set of modes represented by the selected preview. Explicit skips are excluded. A single mode $m$ receives support

$$
s(m)=\sum_{i\in\mathcal C}\mathbf 1[m\in W_i].
$$

Freeze the mode with highest support. Ties favor original, then technical, faithful, balanced and adaptive. The evaluation ballot opens only after this step. The scorer compares three predictors against the same reviewed evaluation clips. These are the frozen mode, the per-clip machine prediction and an always-original baseline.

$$
\mathrm{agreement}(p)=
\frac{\sum_{i\in\mathcal E}\mathbf 1[p(i)\in W_i]}{|\mathcal E|}.
$$

**Illustrative calculation.** If the reviewer chooses an option representing both original and faithful on one clip, each of those predictors gets credit for that clip. If two of three reviewed choices match a predictor, agreement is 2/3. With only three clips each changed vote moves the result by one third. This example is hypothetical. No personal votes have been inferred.

Agreement is top-choice agreement with ties. It cannot measure an entire ordering, preference intensity or consistency across repeated sessions. A mode that frequently falls back to original can score well without improving any image. Compare against the always-original result and inspect the number of distinct options.

## 13. Results, reproduction and open questions

All numbers in this section come from the repository's [recorded experiments](TEST_REPORT.md). They describe particular fixtures, versions and local runs. No benchmark here establishes a general improvement in professional footage.

### Three instructive failures

**A numerically accurate bake can change the look.** In the Phase 4 experiment the adaptive candidate had P95 bake error of 0.0351 CIEDE2000, smaller than the faithful candidate's 0.0382. Yet 1.149% of adaptive probes moved outward by more than one 10-bit code. That exceeded the 1% style limit. A faithful reproduction of a changed transformation is still a changed transformation.

**A retry can resolve a veto without establishing improvement.** On 4K D-Log clip 0352 with Teal and Orange, the first candidate exceeded the gamut rule. Attempts two through four shifted protected lighting. The fifth improved 50% of selection frames with mean gain 0.00015. Both were below the 60% and 0.005 requirements. No finalist qualified. The retained cube matched a separately baked original byte for byte. This is a successful fallback, not evidence that the original was optimal.

**A perceptual metric can miss a visible class of defect.** On the synthetic ramp, the reference-identical case measured CAMBI 0.435. Step 4 measured 10.660, yet steps 8 and 16 both measured zero. VMAF reached 100 on all three stepped inputs. These results motivate retaining native gradient checks and reviewing disagreements instead of trusting one aggregate.

### Recorded scale and performance

| Experiment | Observed result | Qualification |
|---|---|---|
| Matched 640 × 360 fixture, CRF 20 versus CRF 42 | PSNR 47.85 versus 32.38 dB. VMAF 98.71 versus 66.67 | Same synthetic content and master |
| Three-clip Quick batch | 14.348 s first run, 0.326 s resumed | All three results reused. Quick skips full decoding |
| Moving 320 × 240 fixture, CPU / MPS | DOVER 4.845 / 3.638 s, FAST-VQA 6.121 / 3.889 s, MUSIQ 1.272 / 1.100 s | Worker inference only. The largest difference in raw means was below 0.00003. Memory and timing depend on device and concurrency |
| Phase 8 pilot | 8 original 4K recordings, 40 clip-mode cases, 32 distinct preview sets, 96 PNGs | 77.145 s summed clip time with warm profile caches. The 65³ grids were evaluated in memory |

The pilot used the locally designed Teal and Orange look. Five calibration clips were Rec.709 and three evaluation clips were D-Log. Session, profile and group are confounded. Results cannot separate those effects. The human preference comparison is pending, and the intended sample of approximately 20 varied originals has not yet been collected. The [implementation plan](IMPLEMENTATION_PLAN.md) tracks this limitation.

### Reproduce and inspect

From the repository root after [setup](README.md#install-on-macos), run the independent synthetic suite without opening a viewer or using personal footage.

```bash
.venv/bin/python3 .agents/skills/video-quality-validator/scripts/test_validator.py
./verify.sh
```

On the tested Mac the default 27.2 SDK could not load the existing SwiftUI State macro. With the installed 26.5 SDK the repository check succeeded using the following command. Verify the path exists before using it on another system.

```bash
SDKROOT=/Library/Developer/CommandLineTools/SDKs/MacOSX26.5.sdk ./verify.sh
```

For a local grade experiment choose a real recording with a verified input profile and an installed compatible look. This example uses the project library's Teal and Orange design. The command creates a fresh report tree when `--out` is omitted.

```bash
source .venv/bin/activate
clip="$HOME/workplace/videos2/DJI_20261113141601_0352_D.MP4"
python3 -m color_engine.cli adaptive-lut "$clip" \
  --look Original/teal-orange.cube --adaptation faithful --closed-loop
```

| Artifact | First question to ask |
|---|---|
| `fingerprint.json` | Which input, baseline, domain and interpolation method were used? |
| `video_profile.json` | Which times and lighting cues support the suggestions? |
| `adaptation.json` | Which offsets were actually applied and did the optimizer retain the original? |
| `validation_decision.json` from closed-loop grading | Which attempts passed style and selection, and was a final test reached? |
| `artistic_preservation.json` | Did the recipe reproduce the nodes and which signature terms changed? |
| `quality_report.json` and `issues.json` | Which technical checks ran and at which times should a human inspect the clip? |
| `encoding_quality.json` and `encoding_frames.csv` | Was the comparison eligible and which aligned intervals scored poorly? |
| `ai_quality.json` | Which models actually ran, on which inputs and devices? |
| `study.json`, `frozen.json` and `agreement.json` | Which clips were reviewed, which choice was frozen and how many held-out choices matched? |

Use the [metric definitions](.agents/skills/video-quality-validator/references/metrics.md), [validation policy](.agents/skills/video-quality-validator/references/validation-policy.md), [LUT sources](docs/lut-sources.md) and [architecture notes](ARCHITECTURE.md) to trace a result. Preserve source and LUT identities, configuration, software versions, sample times and device choices with each experiment. Fixed seeds aid repeatability. Decoders, floating-point kernels and hardware scheduling can still change results.

### What would strengthen the evidence

1. Collect independent recording sessions with varied light, motion, subjects and recording profiles in **both** study groups. Keep edits and alternate encodes of the same take together.
2. Predeclare the look, sample plan, decision limits and treatment of ties. Freeze them before evaluation. If a threshold changes after looking at evaluation results, reserve a new evaluation set.
3. Report fallback rate, missing measurements, unique choices and per-scene disagreements alongside agreement. Use repeated blind judgments to estimate reviewer consistency.
4. Validate actual rendered deliveries separately against matched masters. Review temporal artifacts in motion and color on a managed display. Three stills cannot represent an entire scene.

The practical decision is whether a specific candidate deserves further use. A lower optimization loss, a passing technical screen and a viewer's preference are three different pieces of evidence. Keeping them separate makes disagreements visible and gives the reviewer a concrete reason to investigate.
