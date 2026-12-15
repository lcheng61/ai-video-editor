# Independent review follow-up

Reviewed [ChatGPT](chatgpt_test_review.md) and [Claude](claude_TEST_REPORT_FULL.md) against checkout `32d2149`. The reports used different environments and test scopes. Their pass counts cannot establish real-world grading quality.

## Reproduced and tested

- **F01, unsafe approval.** With three gray samples at 0.28 and a +0.03 candidate, replacing the last sample with NaNs returned ACCEPT with NaN gain. This reproduces a defect in the numerical evaluator. We have no evidence that a real export was approved this way. The evaluator now requires finite, nonempty RGB samples, matching transform shapes and finite measurements. Invalid evidence stops retries and requests review without writing a numeric gain. Tests cover each transform, raw pixels, infinities, overflow and strict JSON serialization.
- **F04, repeated evidence.** The same sample at time zero counted three times previously earned ACCEPT. Require strictly increasing, finite, nonnegative times. Static images at three distinct times still qualify. Requested timestamps alone cannot establish that three distinct frames were decoded.
- **F06, interpolation.** A handwritten red-fastest cube encodes the three pairwise channel products at its corners. Trilinear interpolation gives products and tetrahedral gives pairwise minima. Tests cover six channel orders, ties and a corner without using the production writer to calculate expectations.
- **Claude §6, benchmark checks.** The script now fails on missing cases, invalid mandatory metrics, incorrect lossless identity or reversed compression and quantization trends. It saves diagnostics first. Local SD CRF 20 and 42 measured 47.85 and 32.38 dB PSNR, with SSIM 0.99764 and 0.95072. Ramp steps 4, 8 and 16 measured 56.52, 49.54 and 43.09 dB. The lossless ramp produced infinite PSNR and SSIM 1. All seven synthetic cases passed, including UHD. Manual negative probes caught absent values, NaN and reversed PSNR. Optional libvmaf metrics were available here. CAMBI was nonmonotonic on these ramps, so it remains diagnostic.

## Decisions and discrepancies

- **F02.** Existing `ClosedLoopChecks.test_final_only_once` selects the greatest eligible gain even if the first clean pass ends the search. A warning stays visible. Keep this behavior until blinded comparisons justify changing priority. Add a paired clean-first policy experiment and require a single final evaluation under either policy.
- **F03.** The retry deadline controls starting new attempts. The new fake-clock test crosses the deadline inside one attempt and verifies one final check and no second attempt. A hard wall-clock guarantee would require cancellation and cleanup across subprocesses.
- **Claude §5.7.** The heading mentions 60 seconds. The script has no built-in timeout. Configure a CI job deadline using measured slow-run times and emit each test name before execution.

## Remaining work in priority order

| Priority | Findings | Completion test |
|---|---|---|
| P0 | F01, F04 integration | Inject invalid evidence through the CLI and assert strict JSON, original retained and no selected cube. Track decoded PTS across training, selection and final partitions. Test short clips, VFR and seeks landing on the same frame. |
| P0 | F08 file integrity | Interrupt cube writes and race a competing writer. Publish only complete files without replacement. Verify that the bytes parsed match the registered digest even during a source swap. |
| P1 | F05 and Claude automation | Align setup and existing environments with Python 3.11 for file_digest or provide a tested fallback. Run named color and validator tests plus the checked benchmark in headless CI. Run Swift and opt-in Vision checks on macOS. Exercise FFmpeg builds with and without libvmaf. Add focused library scan tests. |
| P1 | F06, F09 transform accuracy | Add independent tagged 10-bit limited and full range fixtures, explicit profile mismatch cases and held-out bake-error limits for each grid size. Retain the original when a candidate exceeds validated bounds. |
| P1 | F07, F10 calibration | Separate calibration and evaluation clips by scene and profile. Collect blinded, randomized human preferences and artifact labels. Report uncertainty, model correlation and protected-lighting failures. Treat protection as a bounded adjustment and use original mode for a locked look. |
| P2 | F11 style distance | Measure derivatives within ordered ramps only. Permuting unrelated patch groups must leave the result unchanged. |

## Reproduce from the repository root

```sh
source .venv/bin/activate
PYTHONPATH=. python3 tests/validator_checks.py AuditRegression ClosedLoopChecks.test_retry_deadline_during_attempt ClosedLoopChecks.test_final_only_once
python3 tests/benchmark_encoding.py
./verify.sh
```

The benchmark writes under `reports/encoding-benchmark-*/`. Full verification on this Mac used `SDKROOT=/Library/Developer/CommandLineTools/SDKs/MacOSX26.5.sdk`. Use an installed compatible SDK. No personal footage or model installation is needed for the focused checks.
