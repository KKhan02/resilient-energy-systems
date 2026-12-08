# SEEDExchange | Study A course teaching series

**Active replacement series.** This replaces the earlier three teaching notebooks; their original versions remain in Git history, not as alternative active lessons. The course uses the exact frozen Study A source and course dispatch implementation. No new research engine.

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
