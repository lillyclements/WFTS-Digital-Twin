# Exclusion step: regression result

**Result: the rules as written reject 10 files, not the expected 17. 10 files differ.**
No thresholds were changed to force a match. `tests/test_exclusion.py::test_regression_known_rejects` fails and prints this list.

Data: 284 raw files, 16 of them byte-identical duplicates (removed from analysis, not rejected), leaving 268 unique files.
Sentinels only appear in `test_Jan-13-2026_[11_49_24]`.

## Files that differ

| File | Expected | Rules give | Why |
|---|---|---|---|
| test_Apr-14-2025_[17_50_48] | no_flow_event | accept | PT402 is above +25 psi for only 0.93 s (< 1 s), so there's no pressure event. But the load rises at up to 0.61 lbm/s for 1.5 s, which counts as a flow event under the AND rule. Mean PT402 in the window is 33 psi and slope is +0.56. |
| test_Apr-17-2025_[13_18_03] | no_flow_event | accept | No pressure on either PT. The load rises at up to 0.80 lbm/s for about 1.1 s (net gain only 0.5 lbm), so it counts as a flow event. Mean pressure is +0.51 psi (PT zero offset), so dP > 0. |
| test_Jul-15-2025_[18_06_36] | no_flow_event | accept | Same as above: brief load rise (0.28 lbm/s, net 0.1 lbm), and the PT zero offset gives dP = +0.76 psi. |
| test_Apr-15-2025_[16_42_45] | no_flow_event | nonpositive_dp | No pressure. A 0.55 s load spike (2.1 lbm/s, net −1.25 lbm, probably a bump) counts as a flow event. That's too short for any steady window, so dP can't be computed and lands in nonpositive_dp. |
| test_Apr-17-2025_[05_13_04] | no_flow_event | no_load_increase | No pressure. Load spikes to 4.2 lbm/s for 1.1 s (net −0.15 lbm), which counts as a flow event, then the window slope is negative. |
| test_Feb-20-2025_[23_05_22] | no_flow_event | no_load_increase | PT401 is at about 109 psi above baseline for 11 s, which is a clear pressure event, so it can't be no_flow_event under the written rule. Load is flat (slope −0.0001). |
| test_Feb-20-2025_[23_17_29] | no_flow_event | accept | PT401 is at about 109 psi for 13 s (pressure event). The load gains 0.9 lbm, slope +0.066 lbm/s, so it passes. |
| test_Apr-17-2025_[13_37_40] | nonpositive_dp | accept | PTs read flat at their zero offset (+0.43 psi) while 9.3 lbm of water is collected. Raw mean − 0 psig = +0.43 > 0. It would be −0.006 if the baseline were subtracted. |
| test_Apr-19-2025_[23_46_45] | nonpositive_dp | accept | Same: PTs flat at +0.61 psi, 38 lbm collected. +0.61 > 0 raw, −0.02 with the baseline subtracted. |
| test_Apr-21-2025_[13_15_03] | no_load_increase | accept | PT402 event at 260 psi for 2.2 s, load flat. Window slope is +0.006 lbm/s, which is noise: with a flat load and a ≤ 0 threshold, the sign is close to a coin flip. |

## What would explain the expected list

These are interpretation questions, not threshold values. None of them is applied in the code.

1. **Load criterion.** Several expected no_flow files have short load spikes (bumps, sloshing) that exceed 0.05 lbm/s for about 1 s. The expected list seems to need a stricter test, such as a sustained rise or a minimum net gain.
2. **Which channel is "the test pressure".** Both Feb-20 files have a clear PT401 (fuel side) event. If only PT402 counted, both would have no pressure event.
3. **dP baseline.** The written rule compares the raw gauge mean to 0 psig. Files with dead PTs read their zero offset (+0.3 to +0.9 psi), so they pass. Subtracting the pre-flow baseline makes them about 0. But that flips other dead-PT files both ways (for example, test_Apr-19-2025_[21_46_34] would become a reject at −0.01 psi), so it doesn't reproduce the list exactly either.
4. **Slope ≤ 0 on a flat load is noise-driven.** A small positive minimum (`min_load_slope_lbm_s`, already in the config) would make no_load_increase stable.

## Other notes

- `test_Jan-13-2026_[11_49_24]` ends with a corrupted block, starting where TIME jumps 2.7 s. Besides the −4000/−5000 sentinels, it holds values like −400, −600, −1000 and −2000 that the stated sentinel definition doesn't mask. This doesn't change the result, because the file is rejected (no_flow_event) either way.
- These files have water collected but flat PTs (no usable dP): test_Apr-19-2025_[21_46_34], test_Apr-19-2025_[22_06_38], test_Jan-13-2026_[11_48_40], test_Jan-13-2026_[12_03_07], test_Jan-13-2026_[12_27_16]. They are accepted by the written rules, but the Cv analysis drops them later because it requires dP > 20 psi.
