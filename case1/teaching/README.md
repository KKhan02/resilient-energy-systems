# SEEDExchange | Course teaching series, corrected evidence edition

13 lessons, with original 00–09 exercises retained as historical conditional methodology, each followed by a corrected authenticated evidence exercise. New lessons [10 reserve and RELEASE](10_Causal_Reserve_and_Release.ipynb), [11 conditional outage](11_Conditional_Outage_and_Resilience.ipynb), [12 synthesis and assumptions](12_Course_Synthesis_and_Assumptions.ipynb). The new lesson 11 is an energy-bound exercise while FA5.5a is pending. [Current report](../../course_project/report/COURSE_REPORT_CORRECTED_2026-12-14.md). Original 10/32-cell headless qualification still applies only to original bytes; revised 13/45-cell runtime qualification pending. No new research solves; old default small LP/AC exercises remain. Run from repository checkout using existing qualification command. No student runner credentials required.

## Original series description (historical context)

# SEEDExchange | Study A course teaching series

**Active replacement series.** This replaces the earlier three teaching notebooks; their original versions remain in Git history, not as alternative active lessons. The course uses the exact frozen Study A source and course dispatch implementation. No new research engine.

# The investigation, from the first question to the final decision

**Central question:** How can El Arenal use more local solar electricity within existing transformer limits, while maintaining electrical feasibility and improving resilience?

The lessons follow a single connected story, not isolated software exercises. Each begins with an unresolved question from the preceding lesson, explains the physical foundations and mathematical formulation, constructs or inspects the necessary model, interprets the results, and ends with the next engineering requirement.

| Chapter | Question that drives it | What we discover |
|---|---|---|
| 00 | What are we trying to achieve? | Power, energy, components, two different modeling tools |
| 01 | What data does a defensible comparison require? | Frozen profiles, solar availability, A0/A1 and hourly mismatch |
| 02 | How much solar power can replace grid import? | Bus balance, PV, inverter and scalar transformer constraint |
| 03 | Can daytime energy serve nighttime demand? | DC coupling, battery Links and Store, SOC and chronological optimization |
| 04 | How large should the battery be? | Marginal energy benefits; energy sizing is not electrical sizing |
| 05 | Why is energy balance insufficient? | Impedance, voltage drop, P/Q/S, power flow and equipment limits |
| 06 | What network is actually being modeled? | EPM graph, assumed attachments, STAR/MST comparison |
| 07 | Does the original optimum work on the network? | 38 nighttime failures in the main case despite energy optimization |
| 08 | Can operation resolve those failures? | Nonlinear AC power bounds, chronological SOC correction, reference closure |
| 09 | Does reference feasibility survive uncertainty? | Sensitivity, architecture, PV-only versus BESS portfolio comparison |
| 10–12 | What changes during outage and what does it cost? | Causal reserve, conditional GFL/GFM comparison and economics, pending evidence |

Main case A0 94022 remains the same throughout. Additional territories answer specific questions raised by that case. Short component-level examples teach fundamentals before calling the shared production code. Each code section is commented; equations, worked numerical examples, component definitions and interpretation explain why the code exists. Students should execute in sequence, even though each notebook can also start in a fresh kernel.


## How to start
Check out this teaching branch. Open Jupyter from the repository root, using a fresh kernel per notebook. Reproduce the research environment (Python 3.12.9; PyPSA 1.2.4; pandapower 3.4.0; highspy 1.14.0; numpy 2.3.4; pandas 2.3.3). Install Jupyter, matplotlib, networkx, xarray and dependencies in an isolated environment if necessary. The qualified runner versions are a reference, not a fully locked student environment. Do not use the light core requirements.txt as the heavy solver environment. No GitLab runner credentials needed. Keep the whole checkout, including course_project/source_snapshot/v1 and original results; do not copy notebooks alone.

## Lessons
0. [00 Environment and Orientation](00_Environment_and_Orientation.ipynb)
1. [01 Inputs and Assignments](01_Inputs_and_Assignments.ipynb)
2. [02 PyPSA Grid and PV](02_PyPSA_Grid_and_PV.ipynb)
3. [03 Battery and Dispatch](03_Battery_and_Dispatch.ipynb)
4. [04 Fixed PV Battery Sizing](04_Fixed_PV_Battery_Sizing.ipynb)
5. [05 Pandapower Fundamentals](05_Pandapower_Fundamentals.ipynb)
6. [06 EPM Territories and Topology](06_EPM_Territories_and_Topology.ipynb)
7. [07 Integrated AC Validation](07_Integrated_AC_Validation.ipynb)
8. [08 Corrective Chronological Dispatch](08_Corrective_Chronological_Dispatch.ipynb)
9. [09 Sensitivity and Portfolio](09_Sensitivity_and_Portfolio.ipynb)

## Modes
- Teaching: real inputs and simple component examples; only small local LP/AC exercises. No automatic full-year runs.
- Reproduction: authenticated annual CSV/ZIP evidence; explicit optional production-engine solves, never overwrite original outputs.
- Research: owner-controlled qualified course workflows. The protected execution branch is separate.

Main worked example: A0 94022, ten households, 5 kVA, 5.22 kWp PV, representative 10.24 kWh BESS, 38 original failed hours and zero after corrected reference replay. A0 106039 shows capacity deficiency; 85398 shows energy benefit; 92395 shows architecture sensitivity. EPM topology is evidence; attachments, transformer impedance and proposed network geometry retain their stated uncertainty. Balanced proxy, not measured phase model. Reference feasibility is not robustness or islanding proof.

## Status
Source-authored first edition; notebook execution qualification pending. All cells start with no stored outputs. No claims of tested notebook execution. Lessons 10–12 (reserve dispatch, GFL/GFM outage comparison, economics) will be written against qualified CR05–CR07 evidence; they are not yet completed. No invented outcomes. Course result package and presentation will be consolidated after qualification.

## Team working arrangement
Owner retains responsibility for all scientific workstreams, including broader Studies A/B/C and extensions. Colleagues can learn, reproduce and extend voluntarily; existing contributions preserved and credited. Andrés may continue independent vulnerability/resilience work if agreed verbally, without blocking the owner-led investigation. No additional mandatory modeling packages assigned.

## Execution qualification (candidate)
The qualification harness runs the committed source cells in order, in a fresh Python subprocess for every notebook. It captures logs and generated figures outside the repository and records exact notebook SHA-256 hashes, dependency versions, per-cell pass/fail outcomes and timing. It does not publish to GitLab or run optional full-year calculations. The default 32-cell scope includes the two introductory LP solves and a small set of electrical witness evaluations. It also executes the actual orientation energy-integration cell against synthetic 60-minute and 15-minute fixtures, with irregular, duplicate, descending and singleton timestamps expected to fail.

From the repository root, in an isolated compatible Python environment:

```bash
python case1/teaching/qualify_notebooks.py --output /absolute/path/outside/repository/teaching_check
````

Use a new output directory. On Windows choose an appropriate absolute path outside the checkout. Add `--static-only` for the syntax and arithmetic checks without the power-system solver packages. The static-only result does not qualify execution. The core full-run versions must match the pinned research environment; missing libraries cause an explicit failure, not automatic installation. The direct Python-cell test does not validate Jupyter frontend rendering. Optional annual solver exercises and later resilience/economic lessons remain outside this gate. No production model or data changes.

### Headless execution and Jupyter display
Jupyter users receive rich IPython table rendering. When IPython is absent, the shared setup explicitly displays the same data as plain text. The headless qualification records whether IPython is installed, but does not require or install it. All numerical and scientific assertions, required core package pins, source checks and cell execution requirements remain unchanged. Notebook frontend rendering is outside the headless qualification scope.

### Default execution qualification: PASS
R2 pipeline 3169448882 executed all 10 lessons and 32 default code cells, all six time fixtures passed and 13 figures were generated. Evidence: `course_project/results/teaching_qual_pipeline_3169448882/`. This qualifies headless default execution against pinned core packages, not interactive Jupyter rendering or optional annual solves. Lessons 10–12 remain pending qualified scientific results.
