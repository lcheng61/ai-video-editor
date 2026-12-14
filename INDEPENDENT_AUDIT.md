# Independent engineering audit brief

Use this brief to evaluate AI Video Editor from a fresh clone. It is written for a human reviewer or an independent AI agent. The requested output is an evidence-backed audit report. Treat every claim in the documentation, including prior test results, as a hypothesis to check.

## 1. Questions that matter most

1. **Does minimizing the grading loss improve the image?** Look for cases where a lower loss coincides with lost detail, an unwanted color shift or a worse blind preference result.
2. **Does the validator reject useful adaptations?** Separate failures of the optimizer, overly restrictive validation thresholds and sensible retention of a strong original look.
3. **Is the working color space appropriate?** Compare the display-referred implementation with a validated scene-linear or color-managed workflow where the camera transform is known. Document any assumptions that prevent a fair comparison.

The system under review includes the adaptive LUT engine, the independent video quality validator, the local viewers and the blind preference study. Evaluate individual components and the complete workflow.

## 2. Preserve the evidence

- Begin with a read-only review of the implementation. Keep independent tests in a separate directory or branch. Preserve the failing revision and reproduction steps before proposing patches.
- Start with synthetic fixtures. Use personal footage only with authorization. Keep footage, extracted frames, playback, audio and model inference local. Share only compact measurements and redacted diagnostics.
- Hash valuable source files before and after testing. Use fresh output directories. Never overwrite original footage or third-party LUTs.
- Review [project instructions](AGENTS.md) before executing commands. Obtain approval for large installations, paid services or downloads requiring additional rights. Verify model and checkpoint licenses separately. Record unavailable dependencies explicitly.
- Keep a human reviewer's choices independent. Do not invent votes, reveal the mode labels during review or tune parameters against the final evaluation set.

## 3. Establish a reproducible baseline

The original handoff refers to commit [5957e53](https://github.com/lcheng61/ai-video-editor/tree/5957e53). This brief was added later. For an audit of current behavior, keep the cloned revision and record its full hash. For historical reproduction, use a separate worktree at the handoff commit.

The target is an Apple Silicon MacBook Air M5 with 16 GB unified memory, macOS, Python 3.12, FFmpeg, FFprobe, Xcode Command Line Tools and DaVinci Resolve Free. The primary use case is DJI Osmo Pocket 4 Pro footage, including 4K, 8-bit and 10-bit recordings. Record actual hardware and software versions, along with any deviations from the target.

Follow the [installation prerequisites](README.md#install-on-macos), then run

```bash
git clone https://github.com/lcheng61/ai-video-editor.git
cd ai-video-editor
git rev-parse HEAD
git status --short
sw_vers
uname -m
xcrun --show-sdk-path
swiftc --version
ffmpeg -version
ffprobe -version
./setup.sh
```

Setup creates the project environment and invokes verification. Record its exit status and any intervention needed. Check repeatability separately.

```bash
.venv/bin/python3 --version
.venv/bin/python3 -m pip check
git ls-files '.agents/skills/*/scripts/test_*.py' | wc -l
./verify.sh
.venv/bin/python3 .agents/skills/video-quality-validator/scripts/test_validator.py
```

At handoff, the project reported **22 tracked test scripts** and **58 validator test cases**. These counts measure different things. Check actual test discovery, skipped cases and assertion quality. The base suite uses synthetic media. Passing it does not establish that external checkpoints loaded or that an interactive viewer works.

The development Mac previously failed to compile the existing comparison viewer with the default macOS 27.2 SDK because the SwiftUI State macro plugin was missing. Capture the default failure first. If the older SDK exists locally, try the documented workaround without changing the system default.

```bash
SDKROOT=/Library/Developer/CommandLineTools/SDKs/MacOSX26.5.sdk ./verify.sh
```

Report default and workaround outcomes separately. Investigate whether the problem reproduces on a clean installation.

### Reading map

| Document | What to verify against the code |
|---|---|
| [README](README.md) | Installation, command examples, outputs and user expectations |
| [Algorithms and methodology](ALGORITHMS_AND_METHODOLOGY.md) | Equations, units, thresholds, examples and scientific claims |
| [Architecture](ARCHITECTURE.md) | Data flow, component boundaries and shared dependencies |
| [Implementation plan](IMPLEMENTATION_PLAN.md) | Claimed scope and remaining work |
| [Test report](TEST_REPORT.md) | Prior fixtures, measurements, limitations and reproducibility |
| [Local model guide](docs/local-vqa.md) | Model sources, licensing, devices, sampling and isolation |
| [Metric definitions](.agents/skills/video-quality-validator/references/metrics.md) and [decision policy](.agents/skills/video-quality-validator/references/validation-policy.md) | Measurement eligibility, missing evidence and veto rules |

## 4. Audit priorities

### P0 — Source safety and color correctness

- Trace [cube parsing](.agents/skills/technical-colorist/scripts/cube.py) and [table lookup](color_engine/core.py). Independently check RGB ordering, domains, boundary extension, finite values, exact row counts and unsupported variants. Test 17³, 33³ and 65³ tables.
- Compare tetrahedral and trilinear interpolation against an independent implementation. Include corners, faces, equal fractional coordinates, all six tetrahedral regions and random off-grid points. Record maximum and RMS errors. Test a nonlinear table where the methods differ.
- Trace [profile resolution](color_engine/profiler.py) and [transform composition](color_engine/pipeline.py). Test D-Log, D-Log M, D-Log 2 and Rec.709 separately. Exercise missing, conflicting and ambiguous metadata. Verify the camera identifier from the recording.
- Demonstrate that a combined conversion-and-look table receives the original camera signal. Test for double conversion, incorrect full/limited range handling and unsafe substitution of unknown LUTs.
- Compare input and output resolution, frame rate, timestamps, frame count, bit depth, chroma sampling, audio layout and synchronization against the intended edit. Inspect decoded samples as well as metadata. Check that final rendering never uses analysis proxies. Confirm original checksums remain unchanged.
- Test whether unsupported inputs fail safely and whether a failed item can leave a misleading partial output.

### P1 — Mathematical validity and independence

- Recompute luminance, chroma, exposure proxies, neutral selection, white balance confidence and histogram statistics from known inputs. Check that code-value shifts are distinguished from scene exposure in stops.
- Verify [LUT fingerprints](color_engine/fingerprint.py), neutral derivatives, circular hue differences, gamut excursions and color separation. Check CIEDE2000 against published reference pairs, including hue wraparound and low chroma.
- Reproduce all ten [optimization losses](color_engine/optimizer.py) independently. Check units, normalization, parameter bounds, clipping, finite differences, L-BFGS-B stopping conditions and fallback. Compare default weights with a predeclared sensitivity sweep using calibration clips only.
- Challenge [artistic preservation](quality_engine/artistic.py) with intentional split toning, lifted blacks and changes restricted to one hue. Separate input corrections from creative changes. Confirm recipe replay and exported table accuracy independently.
- Inspect [acceptance](quality_engine/acceptance.py) and [feedback](color_engine/loop.py). Trace actual decoded frame identities across training, optimizer holdout, selection and final testing. Check repeated frames, short clips, variable timing, retry budgets, repeated candidates and failure of the final test. Verify that final evidence cannot guide another attempt.
- Test for metric gaming. For example, lifting a flat black region can reduce its clipped-pixel count without recovering any tonal detail. Record whether the system rewards that change.

### P2 — Perceptual and reference metrics

Evaluate DOVER, FAST-VQA-B, MUSIQ, Apple Vision, VMAF, PSNR, SSIM, MS-SSIM and CAMBI. Record which metrics actually ran. Check model revision, checkpoint digest, RGB order, normalization, temporal sampling, resizing, device selection, fallback and score pooling. Compare against upstream inference on identical inputs where feasible.

After the isolated models have been installed and authorized, run

```bash
.venv/bin/python3 -m quality_engine benchmark --models dover fast musiq
```

Inspect the generated benchmark JSON. A successful process exit can include unavailable model results. Verify CPU and Metal separately. Recheck the previous finding that **197 corresponding tensors** in DOVER's technical branch and FAST-VQA-B matched after key mapping. Report tensor names, shapes, comparison method and mismatches. Treat shared evidence accordingly.

For export testing, use an aligned high-quality master with the same edit and grade. Test rejection of offsets, incompatible color representations and different edits. Never use similarity between ungraded Log and an intentional grade to judge artistic improvement. Include stepped gradients to investigate the previously observed nonmonotonic CAMBI response.

### P3 — Engineering quality and usability

- Test fresh installation, dependencies, optional model isolation, missing tools and offline inference. Check license terms for code, weights and LUTs.
- Measure wall time, peak memory and device use on short and long 4K footage. Separate cold startup, decoding, inference, cache reuse and rendering. Identify memory measurements that exclude GPU allocations.
- Interrupt a batch, resume it and change one source, LUT, recipe or setting at a time. Verify cache invalidation, error isolation and protection against stale results.
- Inspect actual viewer playback, paired seeking, wipe controls, issue navigation, native still dimensions, scope labels and preference persistence. Record playback drift with known frame markers.
- Follow documented commands literally. Record missing files, machine-specific assumptions and differences between documented and actual behavior.

## 5. Design independent fixtures

Write expected outcomes before executing the system under test. Avoid using the same production function to generate both the fixture and its expected answer. Save commands, random seeds, input hashes, expected units, tolerances and reasons for those tolerances.

| Fixture family | Include | Independent check |
|---|---|---|
| Analytic transforms | Identity, asymmetric channel permutation, affine gain and nonlinear cross-channel terms | Closed-form values or separately implemented interpolation |
| Color and exposure | Known code shifts, neutral casts, highlight clipping, crushed shadows and saturation changes | Pixel counts, known patch values and measured tail widths |
| Spatial defects | Blur, noise, blocking, ringing and banding at several strengths | Native-resolution regions with known affected coordinates |
| Temporal defects | Flicker, freezes, dropped or duplicated frames, black intervals and color jumps | Injected frame indices, PTS and event duration |
| Integrity failures | Corruption, incorrect metadata, lost audio, scaling and depth changes | Independent probe, decode and file hashes |
| Artistic controls | Night scenes, warm sunsets, neon, vintage lift, grain, soft focus, monochrome and teal-orange | Expected intent documented before review |
| Temporal controls | Deliberate fades, cuts, static shots and lighting changes | Separate intentional transitions from injected faults |

For each defect class report true positives, false positives, false negatives and true negatives with denominators. Define event matching and timestamp tolerance before scoring. Report unavailable measurements separately. Distinguish a low-confidence review cue from a hard rejection. A detector can find every injected defect and still be unusable if it flags most legitimate controls.

## 6. Real-footage protocol

Aim for approximately 20 independent originals spanning daylight, overcast weather, indoor and mixed lighting, night, water reflections, sunsets, people and exposure extremes. Record the actual coverage. Keep related takes and trimmed or re-encoded copies in one group. Balance camera profiles and lighting across calibration and evaluation where practical.

The previous pilot used eight originals from two sessions. Its five calibration clips were Rec.709 and its three evaluation clips were D-Log. Recording profile and study group were confounded. Real human preference agreement was still pending at handoff.

Compare these five conditions using the same source frames and the same verified look for the four creative conditions.

| Condition | Transformation |
|---|---|
| A | Technical Rec.709 baseline |
| B | Original creative LUT |
| C | Faithful adaptation |
| D | Balanced adaptation |
| E | Adaptive optimization |

Follow the [blind study workflow](README.md#phase-8-blind-preference-study). Predeclare eligibility, ties, skips and decision thresholds. Freeze calibration before evaluating the held-out recordings. Keep machine predictions hidden during voting. Count fallback to the original separately from a genuinely distinct adaptation. Compare human agreement against an always-original baseline.

Inspect motion and actual rendered outputs separately. Three representative stills cannot establish temporal quality. For each condition report technical changes, artistic deviation, newly introduced defects and the proportion of clips where an adaptation provided measurable value. Distinguish a useful correction blocked by policy from a candidate that never improved. If human judgments are unavailable, leave preference findings unverified.

## 7. Required report

Deliver an executive summary, a reproducible environment and command log, an architecture assessment, mathematical checks, independent fixture results, performance measurements, license findings, test coverage gaps and prioritized recommendations. Include both successful and failed reproductions.

Use one verdict per capability. Define the tested scope precisely.

| Verdict | Meaning |
|---|---|
| PASS | Evidence satisfies all stated criteria in the tested scope |
| PARTIAL PASS | Some criteria pass, with identified gaps or restrictions |
| FAIL | A reproducible result violates a stated criterion |
| UNVERIFIED | Evidence, rights, dependencies, footage or human judgments are insufficient |
| NOT IMPLEMENTED | Inspection confirms the claimed capability is absent |

For every finding include an identifier, severity, affected commit, file and line references, reproduction steps, expected and observed behavior, measured impact, confidence, proposed correction and regression test. Label unconfirmed hypotheses separately. Prioritize source damage, silent color errors and false approvals above cosmetic issues.

### Final assessment

1. Which mathematical claims hold, and under which assumptions?
2. Does adaptation consistently outperform the original LUT? How often does it fall back?
3. Does it preserve the intended look within defensible limits?
4. Are the quality measurements scientifically meaningful for the tested footage?
5. Is the validator sufficiently independent of the optimizer? Which inputs or assumptions do they share?
6. Is the workflow safe for valuable originals?
7. Which tasks, if any, are ready for professional use? What still requires human supervision?
8. What are the ten highest-priority improvements, ordered by risk and expected benefit?

State what evidence would change each major conclusion. Keep proposed fixes separate from the audit of the original revision.
