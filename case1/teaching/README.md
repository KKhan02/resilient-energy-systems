# SEEDExchange | Current course teaching sequence

One active series of 13 lessons, 39 default code cells, based only on the corrected split-phase, storage and qualified 24-hour outage evidence. No historical AC results or obsolete executable exercises in the active notebooks. Each lesson introduces physical concepts, reads authenticated evidence and interprets the result. No new annual simulation or solver execution. [Current working report and Appendix A](../../course_project/report/COURSE_REPORT_CORRECTED_2026-12-14.md).

- [00 Environment and Orientation](00_Environment_and_Orientation.ipynb)
- [01 Inputs and Assignments](01_Inputs_and_Assignments.ipynb)
- [02 Grid and PV Energy Model](02_Grid_and_PV_Energy_Model.ipynb)
- [03 Battery and Dispatch](03_Battery_and_Dispatch.ipynb)
- [04 Fixed PV Battery Sizing](04_Fixed_PV_Battery_Sizing.ipynb)
- [05 Split Phase AC Fundamentals](05_Split_Phase_AC_Fundamentals.ipynb)
- [06 EPM Territories and Topology](06_EPM_Territories_and_Topology.ipynb)
- [07 Integrated AC Validation](07_Integrated_AC_Validation.ipynb)
- [08 Corrective Chronological Dispatch](08_Corrective_Chronological_Dispatch.ipynb)
- [09 Sensitivity and Portfolio](09_Sensitivity_and_Portfolio.ipynb)
- [10 Causal Reserve and Release](10_Causal_Reserve_and_Release.ipynb)
- [11 Conditional Outage and Resilience](11_Conditional_Outage_and_Resilience.ipynb)
- [12 Course Synthesis and Assumptions](12_Course_Synthesis_and_Assumptions.ipynb)

## Run the lessons

Use a full repository checkout of the course branch (the authenticated data and Git objects are required), Python, numpy, pandas, matplotlib and Jupyter. Open one notebook at a time in a fresh kernel. No runner credentials needed. The headless qualification uses numpy 2.3.4 and pandas 2.3.3, verifies every source cell, six valid/rejected clock fixtures and generated figures. Run from repository root with `python case1/teaching/qualify_notebooks.py --output /absolute/path/outside/repository/current_teaching_check`. The prior 13/39-cell edition passed default headless qualification in pipeline 3196720027 at d59dc8c6. Lessons 09, 11 and 12 and the shared evidence helper now include final qualified source/island/recovery results; the final 13/39-cell edition passed pipeline 3200549315 at e38cfe16. [Qualification evidence](https://gitlab.com/KKhan02/resilient-energy-systems/-/jobs/18982845816/artifacts/browse/course_project/outputs/teaching_final/). Lessons 10–12 and the shared helper now include qualified FA5.7 calendar-month, matched reserve and consecutive-outage evidence. Requalification of these changed bytes is pending. No new scientific solves.
