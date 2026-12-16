# Independent video quality validation

Phases 0 through 8 include an initial human-study pilot. The first Phase 9 scorer and Phase 10 synthetic challenges are implemented. See [measured results](TEST_REPORT.md#phases-9-and-10). Each future phase requires synthetic positive and negative controls, an isolated test command, full verification, measured resource use, documented limitations and local reports. No model downloads without approval.

| Phase | Acceptance criteria | Status |
|---|---|---|
| 0 Audit | Inventory skills, dependencies, filters, reuse points and gaps. Verify existing suite and optional filter availability | Complete, see [audit](ARCHITECTURE.md) and [test report](TEST_REPORT.md) |
| 1 Integrity and color | Standalone and paired checks, explicit delivery requirements and edits, decode and timestamps, checksum, bounded color statistics, known patch differences, conservative reporting | Implemented for supported local files and verified display conversions. See limitations below |
| 2 Spatial and temporal | Native crops, shot-aware motion and flicker, freeze and duplicate content checks, gradients, ringing, blur, blocking and noise. Compare positives against static shots, fades, night, grain, warm and soft looks | Implemented as heuristic review cues. See TEST_REPORT.md |
| 3 Reference metrics | Require same-grade confirmation and check temporal, format and model compatibility before per-frame and aggregate VMAF, SSIM, MS-SSIM and PSNR. Benchmark CAMBI on known native gradients | Implemented for tagged matched SDR pairs. Synthetic benchmarks recorded |
| 4 Art direction | Compare original and adapted signatures in compatible domains with independent probes and a verified technical baseline. Keep technical corrections separate | Implemented with independent metrics and recipe checks |
| 5 Feedback | Separate optimizer, validator and final holdouts. Test fallback, reject, reoptimize and human review. Cap attempts at five and retain best valid candidate | Implemented with provisional thresholds |
| 6 Project review | Resumable, isolated batch results and outliers. Synchronized local inspection, scopes, issues, preferences and contact sheets | Offline viewer and resumable batch implemented |
| 7 Optional models | Review rights, approve installs, benchmark CPU and MPS, report missing models explicitly | Apple Vision and optional isolated DOVER, FAST-VQA-B and MUSIQ tested. CPU and MPS measurements recorded for noncommercial evaluation |
| 8 Calibration | Approximately 20 representative DJI clips, disjoint calibration and final groups, five grading variants and independent human judgments | Eight-clip pilot prepared. Human votes and expanded coverage pending |

Phase 1 uses cadence evidence for possible timing problems. Repeated content, missing visual events and real lip sync need additional analysis. It measures display-level shadow and highlight tails, cast, saturation and separation. Recovering a transfer curve, identifying people or inferring scene exposure from an unknown image is outside these measurements. Phase 3 requires co-registered references and Phase 4 handles LUT approximation and skin patches.

## Unattended cinematic benchmark

Follow [the benchmark protocol](docs/CINEMATIC_BENCHMARK.md). Each stage preserves the existing human study, footage and thresholds. Separate historical policy replay from new measurements.

| Phase | Deliverable | Exit check |
|---|---|---|
| 9 | Read-only study scorer, distinct preview groups, within-shot deltas, auditable selection reasons, resumable local reporting | Pilot reconciles with saved metrics, rejects invalid or changed evidence and never writes votes |
| 10 | Known defects, intentional controls, inverse recovery, real optimizer versus supplied candidates | Detect a selector that always keeps the original, verify order independence and report misses separately from software errors |
| 11 | Contiguous motion windows, decoded PTS separation and multidimensional cinematic attributes | Time-localized evidence, coverage and intentional-cut controls |
| 12 | Optional VADB-Net | Verify rights and measure memory, coverage and repeatability on target hardware before adoption |
| 13 | Optional local Qwen visual critique | Blind A/B reversal, schema validation and abstention under disagreement |
| 14 | Evaluator comparison and optional fusion | Locked session-disjoint labels, uncertainty and a paired advantage over the strongest baseline before fusion |
| 15 | Regression and feedback pipeline | No final-test reuse, bounded retries and no unsafe approvals in the defined controls |

## Phase 11–13 implementation status

The [paired comparison command](docs/cinematic-models.md) now records decoded partitions, motion and appearance observations. Phase 11 has passed synthetic and two real-file identity checks. Cross-run optimizer partition provenance and semantic depth remain open. Phases 12 and 13 have isolated adapters and contract tests. Both VADB and Qwen3-VL-4B have explicit installers and passed trained synthetic checks on the Mac. Both still need independent validation and held-out preference tests. Keep the outputs advisory.

## Phase 14–15 status

The [paired tournament and loop regression commands](docs/evaluator-comparison.md) are implemented. The tournament supports descriptive replay and a separate locked calibration experiment. Real session-disjoint labels remain outstanding. No fusion policy is deployed. Six deterministic loop controls and a saved DJI audit passed. The loop checks requested sample separation and bounds retries. Independently tracing actual decoded frame identities through every optimizer seek remains outstanding.
