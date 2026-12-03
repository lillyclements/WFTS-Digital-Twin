# WFTS Injector Flow Simulator

An interactive simulator of the USC Liquid Propulsion Laboratory Water Flow Test Stand (WFTS), built for AME 310 (Part F: steady-flow devices combined with transient tanks).

You pick one of the injectors found in the data, set the regulator pressure, flow time and water load (up to 7 gal), and run the stand. The app then shows:

1. load cell mass vs time, where the slope is the mass flow
2. mass flow vs time
3. a second tab showing the same run measured with the FS-102 flowmeter (ifm SU8621 ultrasonic) instead, and how the two methods compare
4. Cv vs Q for every real and simulated run, showing that Cv stays constant as pressure changes

**Clear runs and reset** puts every input back to its default, clears your simulated runs and blanks the graphs until you change something.

## Run it

```
pip install -r requirements.txt
streamlit run app.py
```

## Pages

- **Intro:** full-screen animation of a methane engine. You set the LOX and methane injector Cv and watch the mixture ratio; at the right mix the rocket lifts off and reveals the way in. "Skip intro" is always there. If `static/intro.mp4` exists, it plays muted behind the scene.
- **Tour (optional):** after the intro, the app asks if you want a tour. It dims the screen except one part of the stand at a time and explains it: the injectors, Cv, PT402, the load cells, the flowmeter, and how Cv is calculated. The Tutorial button brings it back.
- **Test stand (home):** pick an injector, set the run, watch the live test. Tabs for load cells and flowmeter, plus Cv vs Q. A big TRY MISSIONS button sits at the bottom.
- **Missions:** six short learning games, each on the full test stand: Cv stays the same, Hit the test flow, Don't run dry, Name that injector, Which sensor wins?, What broke? Each starts with a click-through explainer, gives feedback after every test, has hints, and has no limit on tries. Nothing needs to be calculated by hand.
- **Points:** every mission is worth points (100 to 500, harder = more). Finishing all seven unlocks the WFTS Master animation.
- **Hard mode (mission 07):** the full P&ID with both water lines. Line up the valves, set REG-301 and REG-302 so line 2 flows 1.25× line 1, fire, and win the Lead Test Conductor prize. The valve line-up is our reading of the P&ID, not the lab's written procedure.
- **Full P&ID toggle:** on the home page, shows the whole stand with line 1 (fuel side) and line 2 (ox side) labeled.
- **What you learned:** after each mission: what you did (with your numbers), what the simulator did, and the theory.

## How it works

- **Flow path** (ox side of the P&ID): PI-302 → REG-302 → WT-202 → PBV-402 → FS-102 → PT402 → test article → catch tank on LC401-404
- **Model** (`wfts_model.py`): transient mass and energy balances on the pressurant tank and WT-202 ullage, including wall heat Q̇ = UA(T_amb − T_gas), a steady-flow regulator (h_in = h_out), and steady flow through the feed line and injector, Q = Cv√(ΔP/SG). UA = 0 gives the adiabatic limit.
- **Heat loss** (home page, section 04): heat into each tank, gas temperature changes, and the feed-line water outlet temperature from ṁ·cp·dT = −Q̇. Room temperature, water temperature and the three UA values are set in the Heat transfer expander.
- **Steady state vs isentropic** (home page, section 05): the full model against three no-regulator references using the same injector, feed line and water: steady state (pressure held at the setpoint), isentropic ullage (P·V^γ = const) and isothermal ullage (P·V = const). Also checks the pressurant tank temperature against T0·(P/P0)^((γ−1)/γ).
- **Data reduction**: the same method as the team's `WFTS_SAv4` MATLAB script. The run starts when PT402 passes 25 psi, 1.8 s and 0.36 s are trimmed from the ends, the load cell slope gives ṁ, then Q = Δm/(ρΔt) and Cv = Q√(SG/ΔP).
- **Flowmeter model**: SU8621 spec sheet. Range 0.26–63.4 gpm, accuracy ±(1% of reading + 0.5% of full scale), repeatability ±0.2% FS, resolution 0.02 gpm, response under 0.25 s. No calibration offset is added; the spec is shown as a band.
- **Injectors**: 130 clean runs from Feb to Apr 2025, not labeled by injector. They're grouped by measured Cv with a Gaussian mixture, and the number of groups is chosen by the lowest BIC (1 to 8 tried), which gives 5 (A lowest Cv, E highest). Valve characterization runs (needle valve and ball valve folders) are left out.
- **Uncertainty**: Cv uncertainty comes from the real runs using the team's WFTS_SAv4 method (Kline-McClintock, 95% prediction interval on the load-cell fit, PT error = 1% of reading + 2σ). The flowmeter tab combines the SU8621 spec with the same real PT error.
- **Real vs simulated**: every live test, mission and fault is simulated and tagged SIMULATED. The injector Cv values, load-cell noise and pressure scatter come from the real files.
- **Browser to Python**: the intro and the live panel post messages to the page when a button is pressed or a test ends; a small `st.components.v2` bridge in `app.py` passes them to Python.

## Files

| File | What it does |
|---|---|
| `app.py` | Page router, bridge, styling |
| `wfts_stand.py` | The test stand block used by the home page and every mission |
| `wfts_model.py` | Thermodynamic model (with wall heat), synthetic load cell signal, data reduction, `heat_summary`, `reference_cases`, `pressurant_isentropic_check`, `comparison_table` |
| `wfts_intro.py` | Full-screen intro animation |
| `wfts_tutorial.py` | Guided tour of the stand |
| `wfts_hard.py` | Hard mode: full P&ID valve line-up and dual-line flow |
| `wfts_master.py` | WFTS Master reward animation |
| `static/pid_full.png` | The WFTS P&ID |
| `wfts_missions.py` | Mission cards, mission pages, what-you-learned pages |
| `wfts_faults.py` | Faults for the What broke? mission |
| `wfts_viz.py` | Live panel: animated stand, readouts, graphs |
| `static/fonts/` | Barlow and Barlow Condensed (SIL Open Font License) |
| `data/injector_runs.csv` | One row per real run: injector, ΔP, Q, ṁ, Cv |
| `data/injectors.csv` | Summary per injector |
| `scripts/process_all.py` | Raw DAQ files → one row per flow |
| `scripts/build_injector_tables.py` | Clusters runs into injectors and writes the two CSVs |
| `scripts/extract_lc_noise.py` | Real load-cell noise per injector for the simulator |
| `scripts/exclusion.py` | Exclusion step: writes `data/exclusion_manifest.csv` |
| `config/exclusion.toml` | Exclusion thresholds |
| `tests/test_exclusion.py` | Exclusion tests, including the 17-file regression check |
| `tests/test_heat_and_isentropic.py` | Heat transfer and steady-state vs isentropic checks (no raw data needed) |

The raw DAQ files aren't in this repo. To rebuild the tables:

```
python scripts/exclusion.py "path/to/raw/data"
python scripts/process_all.py "path/to/raw/data" runs.csv
python scripts/build_injector_tables.py runs.csv
python scripts/extract_lc_noise.py "path/to/raw/data" runs.csv
```

`extract_lc_noise.py` saves one real load-cell wiggle per injector (`data/lc_noise.csv`). The simulator adds it to the simulated catch-tank mass, so the load-cell plot has real measured noise.

The stand, the readouts and the graphs play back together in the browser (`wfts_viz.py`), so pausing freezes all of them at the same instant. Load-cell Q, Cv and mass flow are calculated once, when the test ends; the flowmeter values update live. Double-click an underlined value to see its calculation. Each finished test is added to the Cv plot automatically. Graphs are static (no clicking), so nothing can be hidden. `static/plotly.min.js` is served by Streamlit (`enableStaticServing` in `.streamlit/config.toml`) so the graphs work without internet. KaTeX (`static/katex`, MIT licence) renders the equations.

## Data exclusion

`scripts/exclusion.py` writes `data/exclusion_manifest.csv`, with one row per raw file and a status of `accept`, `reject` or `duplicate`, plus a reason. Raw files are never deleted or edited. `process_all.py` only reads accepted files, `build_injector_tables.py` drops anything not accepted, and the app lists every excluded file with its reason.

- Sentinels (pressure ≤ −3500 psi, load cells at multiples of about −65000 lbm) are masked as NaN before any calculation. Rows are kept.
- Byte-identical duplicate files are removed from the analysis.
- Reject reasons: `no_flow_event`, `nonpositive_dp`, `no_load_increase`. The rules are in the docstring of `scripts/exclusion.py`.
- All thresholds are in `config/exclusion.toml`.
- Tests: set `WFTS_RAW_DIR` to the raw data folder, then run `python -m pytest tests -v`. The regression test checks the 17 known rejects. It currently fails, and `docs/exclusion_regression_report.md` explains each difference.

## Assumptions

- N2 is an ideal gas with constant specific heats; water is incompressible, SG = 1
- Pressurant tank and ullage exchange heat with the room through their walls, Q̇ = UA(T_amb − T_gas). The UA values (6 W/K pressurant tank, 3 W/K ullage, 2 W/K feed line) are estimates from natural convection, h ≈ 10 W/m²·K times the wall area, not measurements. UA = 0 is the adiabatic limit
- Water side is quasi-steady (no line inertia); the first ~1.8 s of each run is skipped for this reason
- The injector sprays into air, so the PT402 gauge reading equals the injector ΔP
- Cv is a constant of the geometry (turbulent, non-cavitating flow)
- Pressurant tank size, regulator flow area and WT-202 volume are estimates
