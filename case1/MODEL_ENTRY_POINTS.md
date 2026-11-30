# Model and source navigation

**Source reference:** frozen research snapshot bdf020489d8205c35f5351feea60d91ecc8d1c8a, with current paths retained during consolidation. This is a reading guide, not a new model or an execution instruction.


## Current shared-core entry points (30 November 2026)

The original physical and optimization equations remain at their signed paths below. The consolidated interface lives in [core](core/README.md), with [energy_interface.py](core/energy_interface.py), [ac_point.py](core/ac_point.py), [Study A compatibility](core/a_adapter.py) and [Study B controller compatibility](core/b_adapter.py). [integrated_replay.py](workflows/integrated_replay.py) joins the energy and AC stages for bounded replay. The synthetic integrated qualification passed 48/48 comparisons; archived B42 integrated qualification passed 360/360 selected policy comparisons. Existing production campaign callsites remain unchanged. The freeze prohibits new science. Read [teaching notebooks](teaching/README.md) in order for a short executable demonstration; their code-cell gate passed 11/11.

## 1. Physical system and research question

Household electricity demand varies hourly. Solar PV produces energy on the DC side; a DC-coupled battery stores surplus energy. The inverter supplies the AC network. The grid supplies the deficit. We study which shared hardware and schedule are economically promising, and whether the physical network can carry those injections without voltage or thermal violations.

Energy-system model: demand + PV availability -> PyPSA sizing/dispatch -> inverter active-power schedule and SOC.
Electrical model: individual household traces + network geometry and impedance + inverter P/Q -> pandapower -> bus voltages, loading, losses and PCC exchange.
Control feedback: identify feasible active-power corridors and reactive-power alternatives, then reoptimize chronological battery operation where justified. The process does not turn a single sampled AC pass into an annual result.

## 2. Open these files first

| Read in order | Actual file | What to explain |
|---|---|---|
| 1 | [PyPSA model](studies/pypsa_joint_optimization_v1/model.py) | Settings 49–84; transformer proxy 86–100; network 103–162; investment constraints 165–216; solve 219–226; extract/summary 229–291 |
| 2 | [Fixed hardware](studies/ac_aware_redispatch_v1/fixed_hardware.py) | Manufacturer physical SOC conversion 45–58; solver 83–148; exact hardware and hourly P corridors |
| 3 | [GIS topology](studies/epm_gis_pandapower_v1/epm_topology.py) | Source GIS graph, provisional attachments and assumed conductor parameters |
| 4 | [AC network builder](studies/epm_gis_pandapower_v1/run_epm_validation.py) | build_net 66–96; historical hourly example 109–173 |
| 5 | [Study A individual-load model](studies/SEEDExchange_StudyA_v6_LocalRunner/seed_study_a_v6.py) | inject_individual_loads 608–623; solve_ac_hour 626–688; use this instead of historical equal allocation to explain modern individual profiles |
| 6 | [Study B integration](studies/SEEDExchange_StudyB_Integration_v1/run_b4_exact_cohort_pilot.py) | Reuses the fixed-hardware solver, source trajectory validation and AC builder |
| 7 | [Study B control](studies/SEEDExchange_StudyB_Integration_v1/run_b42_control.py) | measure 120–145; all-LV versus household voltage checks; bounded control probes |

### PyPSA

The three energy buses are AC, SOLAR_DC and BATTERY_DC. A generator represents PV availability; links represent inverter conversion and battery charge/discharge; a Store represents energy state. The original model selects integer panel and battery counts and discrete inverter ratings using Linopy/HiGHS. It uses 8760 hourly snapshots for annual scenarios, with perfect foresight. The transformer screen limits active exchange using a proxy for reactive demand; it is not an AC power flow.

Read [full_study.py](studies/pypsa_joint_optimization_v1/full_study.py) for the archived investment campaign and [its numerical table](studies/pypsa_joint_optimization_v1/outputs/full_study/complete_study_results.csv) for existing results. Do not rerun this campaign merely to explain it. Fixed hardware reuses the same energy equations, cyclic SOC and efficiency model; it adds a manufacturer physical-SOC floor and optional hourly active-power limits.

### pandapower

The builder creates the upstream grid, transformer, LV buses, lines, household loads and shared inverter. It uses a balanced-equivalent factor of three and converts the model's kW/kVAr quantities to pandapower MW/MVAr. This is not a measured unbalanced split-phase feeder. Load Q is calculated from active load and power factor. BFSW solves the AC operating point. Bus voltage, transformer and line loading, PCC power and losses are extracted.

The historical network builder is reused across both A and B. The old simulate_hour uses an aggregate allocation; Study A v6 uses exact household identities and individual traces. Study B4.2 reports household and all-LV pass separately. Do not mix these acceptance flags or alter their tolerances.

### Integration and control

- [Annual trajectory qualification](studies/ac_aware_redispatch_v1/validate_annual_ac.py): rejects inconsistent input chronology, load and battery evidence before AC replay.
- [Local Q(U) control](studies/epm_gis_pandapower_v1/hil_voltvar.py): inverter capability and voltage-dependent reactive power.
- [Coordinated Q control](studies/epm_gis_pandapower_v1/coordinated_q_control.py): bounded AC point selection.
- [Annual active-power feedback](studies/ac_aware_redispatch_v1/run_annual_feedback.py): derives P corridors and reuses fixed-hardware chronological optimization.
- [B4.3 annual replay](studies/SEEDExchange_StudyB_Integration_v1/run_b43_head_q0_annual.py): imports B4.2 measure; annual research paused. [Original recovered input archive](studies/SEEDExchange_StudyB_Integration_v1/outputs/b4_2026-11-28/B4_VERIFIED_ANNUAL_TRAJECTORIES.zip) is preserved.

## 3. Study-specific navigation

| Topic | Current source or evidence location |
|---|---|
| Study A preparation and household mapping | [Local preflight](studies/SEEDExchange_StudyA_LocalPreflight_v4/) |
| Study A integrated PV/BESS | [Study A PV+BESS](studies/SEEDExchange_StudyA_PVBESS_v1/), [annual portfolio](studies/SEEDExchange_StudyA_PVBESS_AnnualPortfolio_v1/) |
| Study A synthesis and battery investigations | [Synthesis](studies/SEEDExchange_StudyA_Synthesis_2026-11-22/), [battery closure](studies/SEEDExchange_StudyA_Battery_Closure_2026-11-24/) |
| Study B | [Integration and evidence](studies/SEEDExchange_StudyB_Integration_v1/), [annual entry plan](studies/SEEDExchange_StudyB_Integration_v1/B43_ANNUAL_VALIDATION_ENTRY_PLAN.md) |
| Study C precursor | [Site A solar resource](studies/site_a_solar/) |
| Historical alternative dispatch | [v3 documentation](README.md), [legacy models](legacy/) |

## 4. Explain in a meeting

Start with the physical system, then explain energy versus electrical feasibility. Open the PyPSA network constructor and optimization constraints; show the battery SOC and grid exchange outputs. Open pandapower build_net and an individual-load replay; explain how voltage and loading follow from impedances and injections. Finish with B4 integration, the role of Q and P feedback, and why sampled checks cannot certify annual feasibility.

The eventual teaching notebooks should call these existing engines, not independently reimplement them. A common numerical interface and explicit historical acceptance adapters are consolidation targets, not already qualified replacements.

## 5. Boundaries

Research scope: [approved A/B/C methodology](RESEARCH_SCOPE_APPROVED_2026-11-07.md). Current state: [root handover](../PROJECT_HANDOVER_LIVE.md). The principal research voltage band is 0.95–1.05 pu; the historical 0.97–1.03 band is a sensitivity. PF assumptions, transformer ratings, service routes, conductor limits and costs remain study inputs, not verified utility specifications. Night Q is disabled absent manufacturer evidence; grid-connected perfect-foresight results are not a real-time control or islanding demonstration.

## Production migration gate

Both archived integration subsets passed. See [production migration acceptance plan](repository_audits/consolidation_2026-11-29/PRODUCTION_MIGRATION_PLAN.md). Existing scientific callsites remain unchanged under the freeze.

## Qualified production orchestration and dependency navigation

The [plan-only production interface](workflows/PRODUCTION_PLAN_V1.md) and [bounded execution candidate now promoted](workflows/PRODUCTION_EXECUTION_V1.md) passed their defined regression gates. See [repository navigation](REPOSITORY_NAVIGATION.md) for current evidence and retention decisions. Full annual production, investment, causal dispatch, feedback and Study C migration are not qualified.

## Owner release, 30 November 2026

The owner accepted the bounded consolidation and explicitly lifted the scientific freeze. See [current release policy](../REPOSITORY_CONSOLIDATION_FREEZE.md). Earlier freeze wording above describes the historical qualification phase. New science may proceed within the approved research scope; the bounded shared adapter does not by itself qualify annual execution.
