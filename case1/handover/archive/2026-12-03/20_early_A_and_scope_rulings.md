Two distinct comparisons: first **matched total hardware and the same customer/time series**, keeping aggregate PV, battery energy, battery power and inverter AC capability comparable to isolate placement and clustering; second **architecture-specific feasible hardware** to see if savings in network losses/feeder sizes/line headroom justify extra inverters, batteries, control, protection, meters and cables. Second step does NOT require re-solving 6,840 tasks; use archived candidates and targeted optimization only for genuinely new constraints/new separate cluster investments. Investigate potential **inter-cluster benefits**, with strict separation of independent LV territories, commercial energy sharing versus real physical interconnection. Never casually parallel transformer secondaries, pretend cluster transformers have spare headroom or double-count households; a physical tie requires documented feeder/protection/metering and EPM authorization. Existing `case1/studies/annual_shared_pvbess` and `architecture_comparison` prototypes are reusable source work.

### Shared engineering parameters (APPROVED as planning screens, not regulatory certification)

- 2025 gridded NASA weather and **distinct** stochastic annual household profiles, reproducible seeds and profile IDs; not individually metered actual household demand.
- Model **106039=5 kVA**. Load PF 0.98 reference, principal PF 0.95/0.98/1.00, PF 0.90 optional inductive stress only; user report on Colombian PF1 convention is a modelling rationale, **not verified universal grid code or actual household PF measurement**.
- Proposed engineering voltage band **0.95–1.05 pu**, prior **0.97–1.03 pu** as strict sensitivity; transformer and cable <=100% model thermal limits (with uncertainty), separate from local statutory duration rules.
- Manufacturer battery DoD assumption corresponds to **20% minimum physical SOC**; full chronological battery charge/discharge and inverter power constraints. Night reactive Q **off** until manufacturer supports verified auxiliary VAR service.
- PV/BESS options and control, actual LV phases/protection, selected conductor parameters, tariff, site costs and customer-service routing remain source/assumption sensitive; historic 25-year/6%-discount HOMER/quote lifecycle basis is conditional, explicitly price new cables, meters, protection, switching, civil, utility transformer and connection where plausible. Unknown costs are **unknown**, never zero.
- Do not reintroduce invented critical/deferrable-load fractions. Any resilience/islanding analysis is separate from ordinary grid-connected self-sufficiency and requires credible inverter/protection assumptions.

### Required order and safeguards

**A first:** systematically complete equipment selection vs EPM-backed customer-group voltage, loading, line-length, control, PF and SOC-consistent annual feasibility; consolidate user's finished annual candidate jobs and historical source. Existing Q/inverter-location critical-hour studies are inputs.

**B second:** proximity-based 5–15-house spatial grouping, transformer siting, star and MST, independent stochastic house profiles and A's electrical/energy/control workflow, extending stored hardware pool as necessary.

**C third:** Site A-to-94022, then new 5 kVA transformer star/MST fallback and alternate rating sensitivity if needed, with no northern transformer.

**Architecture:** compare central versus two-plus shared clusters and possible interconnection on physically defensible A/B/C cases with matched-hardware controls then separate feasible-equipment cost improvement.

**Code/output discipline:** keep all work under project root, separate versioned scenario inputs/results/figures/manifests, immutable historical output; use available original PyPSA/pandapower/GIS/solar/AC-aware solvers and results. Assist via downloadable LOCAL code/tests then user's local execution/feedback. Synchronize any new code or data **directly to main only after explicit user permission**. Only this rolling handover may be updated on GitLab on each assistant reply with [ci skip]. Don't add tools or fixed 50-run ceilings.

**Implementation-specific choices still open:** B grouping algorithm and candidate groups per N, transformer siting cost/feasibility rules, line routes/conductors, actual service phase/protection and connection permissions, exact technology-to-architecture assignment, Site A tie-cable routing, additional 10/15 kVA rating conditions, and real physical vs accounting-only inter-cluster linkage. Each must be resolved before it is encoded, but they do NOT reopen the approved overall A/B/C study purpose.

### Recovery of user's prior ZIP export request

User requested aggregation and a ZIP of the **two local 12-house annual candidate AC outputs**. Prepared **read-only LOCAL** `case1/studies/ac_aware_redispatch_v1/export_selected_annual_results.py` plus four standard-library passing regression tests, bundled with `case1/RESEARCH_SCOPE_APPROVED_2026-11-07.md` in downloadable `SEEDExchange_ProjectScope_And_AnnualExport_v1.zip`. Script captures source hourly trajectories, annual AC data, signed manifests and summaries, emits comparison.csv/export_manifest.json/ZIP in a fresh **project-contained** folder, reports missing/inconsistent results without falsely claiming a pass and runs no simulation. This package is **not synced to GitLab** without user authorization.

---


## 0. Instructions for every future assistant turn

Read this file first, then check the live GitLab HEAD and relevant output manifests. **After every substantive reply**, revise this SAME file with decisions, completed actions, results, failures, uncertainties, and next steps. Commit documentation changes with [ci skip] and retain an exportable Markdown copy. Do not recreate a new handover filename. Mark reported, source-verified, planned, running and unverified results distinctly. Preserve all historical numerical results and test evidence. Do not change new topology, equipment ratings, cost assumptions, models or tariffs without discussing substantive design choices with the user. Do not start a new historical optimization sweep simply to reproduce saved outputs.

## Standing research-decision and coding protocol (reconfirmed 6 November 2026)

**This takes precedence over an unqualified "proceed" when a modelling choice remains open.**

1. **Research/audit before coding.** Inspect existing results, source data, GIS geometry, repository history and tests. Use read-only comparisons for unresolved choices.
2. **Discuss substantive choices with the user before implementation.** Present alternatives, physical assumptions, evidence level, advantages/tradeoffs and a recommended choice. Explicitly settle equipment ratings, topology, nested membership, new transformer placement/rating, operating control, PF/voltage limits, costs, tariff, site or protection choices **before encoding them**. Do not infer approval from broad permission to continue.
3. **Once the engineering design is agreed**, implement and test without needless requests for approval of ordinary programming details. Clear bug fixes preserving agreed assumptions can follow a test-first process.
4. **LOCAL-FIRST IMPLEMENTATION, MAIN ONLY (user reaffirmed 7 Nov).** After engineering agreement, prepare downloadable code and test files for the user to run locally. User returns logs/results and iterations remain local. Once changes are substantial and validated, **only after explicit user authorization** synchronize them directly to the existing GitLab **main** branch. Do not create feature branches or merge requests as the default workflow. Never modify code, models, results, site data, or other GitLab files without the user's specific authorization. Documentation-only updates to this handover on main after every reply are the standing exception.
5. Distinguish **approved/implemented/passed/conditional/proposed/open** decisions in all reports. Never invent EPM poles, customer service topology, transformer nameplates, physical connection routes, phase systems, or software-supported reactive/backup capabilities. Park critical/deferrable demand fractions unless separately reapproved.
6. The 5–15-house **main design space**, the two EPM-vs-proposed-LV electrical studies, 50 first-stage economic anchors, and principal PF 0.95/0.98/1.00 were already discussed and agreed. **Still open**: exact proposed nested 15-site membership and supply-point geometry, topology and conductor choice, and matching source trajectories for remote AC results. No new physical network created in this turn.
7. **Earlier exception to MR discipline**: commit `3e9f526` directly changed `batch_archived_campaign.py` and added its regression assertions without the usual MR. It retained the agreed PF choices but has **not been shown to pass local tests**. Treat as pending independent review, not CI-verified. Do not silently overwrite or roll back.

**Explicit standing GitLab permission, 6 November 2026:** Update ONLY this canonical `case1/PROJECT_HANDOVER_LIVE.md` handover on GitLab after EVERY assistant response, with `[ci skip]`. **No other GitLab file, code, model, result, workflow, or dataset may be modified or committed unless the user specifically instructs it.** Local-first downloadable packages and user-run simulations remain the normal development process. Previous 27 October runner-minute guidance still applies to simulations and CI.

## 1. Project purpose and boundary

**Overriding study-design decision:** The entire 5-to-15-household sweep, including both 8-house synthetic cases, is the **primary design space regardless of where households ultimately connect**. The existing EPM GIS network and proposed new LV feeder are **two parallel electrical comparison scenarios** using archived equipment designs. The proposed-feeder topology is a gate only for AC validation of that specific new feeder; it must not block archived frontier analysis, fixed-hardware dispatch preparation, or continued existing-EPM AC checks. The main study is not restricted to current EPM transformer territories.


Research a shared, grid-connected community PV+BESS energy system for El Arenal, San Rafael, Antioquia, Colombia. Compare investment cost, 8,760-hour energy self-sufficiency and physical grid capability, accounting for transformer kVA, LV voltage, conductor ampacity, losses and battery SOC. Keep two distinct network questions:

1. **Existing EPM GIS network:** Mapped transformer/node/conductor data with inferred customer service attachments and phase assumptions. These are provisional but physically informed.
2. **Proposed new community LV network:** A new defined 5–15-household group and supply point. It does NOT automatically share existing EPM transformer territories. Transformer 5 kVA is a provisional hypothesis only.

The original September hackathon supplied community framing, HOMER comparison, initial PyPSA/PV+BESS and outage analysis, spatial groupings, governance and household billing. These remain historical background. 35 mapped candidate properties are available, but they are NOT 35 verified service-to-transformer assignments.

The primary investment engine is PyPSA/Linopy, with a perfect-foresight annual energy chronology. Independent pandapower AC checks test network physics. Energy-only optimality or PCC kVA screening does not imply AC feeder feasibility. Perfect foresight is a planning benchmark, NOT MPC or realistic online forecasts.

