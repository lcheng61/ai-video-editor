# Comparing judges and checking the grading loop

These commands process local reports and synthetic samples. They do not download weights, alter model settings, approve a grade or render media. Use fresh output paths. Run from the project root after setup.

## Phase 14 paired comparisons

Generate a [cinematic report](cinematic-models.md) for each pair of synchronized edits with the same intended look, with the original professional grade on the left and its alternative on the right. Request both judges when generating reports for a joint comparison. Keep the model files, sampling settings and Qwen intent identical across the experiment. The comparison can also report missing models.

Create reports/pairs.json. Each report path is relative to the manifest. Assign a stable session ID to related takes, trims and alternate encodings. Keep each source family in one session.

```json
[
  {"session":"beach-morning","report":"comparison-01/cinematic.json"},
  {"session":"street-evening","report":"comparison-02/cinematic.json"}
]
```

```sh
.venv/bin/python3 -m quality_engine.tournament reports/pairs.json --out reports/comparison-01.json
```

Inspect coverage, decisive_pairs, agreement and the per-pair observations. A positive VADB overall difference favors the candidate. Absolute differences up to 1e-7 count as ties. Qwen must agree in both orders. Missing assessments, ties and abstentions stay visible and are excluded from decisive comparisons. Agreement measures how often the two judges pick the same side. Without labels, preference is null.

### Optional calibration and locked evaluation

Blindly review the same material before reading model predictions. Add a label field to each manifest entry using original, candidate or tie. Omit it for an unreviewed pair. Keep the calibration and evaluation manifests separate. The five-way Phase 8 votes refer to different stimuli and cannot be substituted for paired labels.

```sh
.venv/bin/python3 -m quality_engine.tournament reports/calibration.json \
  --freeze --out reports/judges-lock.json
.venv/bin/python3 -m quality_engine.tournament reports/evaluation.json \
  --lock reports/judges-lock.json --out reports/evaluation-results.json
```

Freeze requires both preference directions and at least two usable sessions. The fitted rule uses the VADB difference and signed Qwen choice. It fits nonnegative weights by session-balanced logistic loss with a 0.01 squared-weight penalty and no intercept. This makes swapping sides reverse the score. The lock records a checksum, file identities, sessions and model fingerprints. Repeated or reversed pairs, mixed revisions and overlapping calibration and evaluation sources are rejected. File hashes cannot detect an unreported re-encode. Preserve the original manifest and lock, and do not refit on evaluation results.

Accuracy is evaluated on the same decisive human-labeled pairs for all methods, averaged within session and then across sessions. A fused tie earns no win. Compare to retaining the original, VADB and Qwen. Starting at five usable evaluation sessions, 2,000 paired session bootstrap samples with seed 409 estimate percentile intervals. Each bootstrap compares fusion with the strongest baseline in that draw. Only a strictly positive 95% lower bound yields an advisory advantage. Five sessions is a reporting floor, not a power calculation. Inspect abstention and coverage before interpreting the result. No method is activated in the grading engine.

## Phase 15 bounded feedback and regression

Run the six deterministic controls without footage.

```sh
.venv/bin/python3 -m quality_engine.regression --out reports/controls-15.json
```

To generate and check a real closed-loop grade, use an installed compatible look. Replace the source and output paths as needed.

```sh
.venv/bin/python3 -m color_engine.cli adaptive-lut clip.mp4 \
  --look Original/teal-orange.cube --closed-loop --max-attempts 5 \
  --budget-seconds 300 --out reports/grade-01
.venv/bin/python3 -m quality_engine.regression reports/grade-01 \
  --out reports/grade-audit-01.json
```

Pass one or more directories containing validation_decision.json. Each audit checks the attempt cap, feedback sequence, recorded sample separation, eligible gain and support, best candidate, one recorded final result and available cube hash. Errors in one folder do not prevent the remaining audits. Exit status 1 means a control or audit failed. A passing audit of a rejection or human-review decision leaves that decision unchanged.

The existing closed loop narrows adjustment bounds using selection evidence only. Its budget limits starting attempts. The six controls exercise a corrected retry, final veto, clipping, invalid input, unchanged evidence and a repeated transformation. They simulate proposals against the actual acceptance and retry functions. The end-to-end validator test also generates a real LUT from synthetic media and checks the output hash. A saved report can establish consistency of recorded timestamps, not which frames a decoder actually returned or how often they were accessed. The controls check final-call ordering directly. Verify exports separately using the validator.

Run focused tests with `PYTHONPATH=. .venv/bin/python3 tests/validator_checks.py TournamentChecks ClosedLoopChecks`.
