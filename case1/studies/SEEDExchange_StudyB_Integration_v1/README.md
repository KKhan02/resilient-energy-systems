# Study B | WP3-to-WP5 integration and entry gates
**27 November 2026 | Proposed interface, not final physical design.**

Study A's selected quantitative assessment and figure publication are complete. Study B is the next principal study under [approved scope](../../RESEARCH_SCOPE_APPROVED_2026-11-07.md). Retain the research division in the team v2 release: Shehan/WP3 develops spatial grouping, siting and route evidence; WP5 integrates electrical and economic models. Do not prescribe WP3's clustering algorithm or repeat its independent research. The following interface describes how to normalize whichever credible method and GIS format WP3 supplies.

## B0: Frozen input gate

[Source audit](B0_SOURCE_AUDIT_2026-11-27.json) checks 306,600 demand values against the original frozen Excel-derived profiles, 8,760 aligned local-hour demand/PV timestamps, 35 fixed coordinate/profile identities and four release-manifest hashes. All pass. The release on main at 80abc7719cfe95b8fa9f9c001e04d5b7e73fb35e is a read-only input source; active modelling remains on sync. 35-house demand is 66,430 kWh/a (1,898 per house), H08 uses house_25_kw. Study A has 34 active homes, 64,532 kWh/a. Any direct A/B comparison must use identical 34-house membership or a separately labelled full-35 expansion comparison, and distinguish per-house indicators from matched totals.

## B1: Group and supply-position hypotheses

Study B uses all 35 properties as the candidate population, N=5..15. Compare multiple plausible geographically compact groups where meaningful, not a forced single nested sequence. Separate overlapping candidate-group experiments from a full disjoint 35-house partition. Only the latter may be summed to a 35-house system result. WP3 chooses and justifies its grouping/siting approach; possible methods for consideration are nearest-neighbour candidate sets, geographically constrained hierarchical grouping and capacitated partitions. Centroid, medoid and practically available supply positions can be compared, not assumed buildable. Distance-only ranking is insufficient for final site selection. Retain H08 in the inventory and make its participation explicit. Northern transformer 137468/NORTH_25KVA excluded. Site A tie is Study C, not a default Study B supply point.

## B2: Proposed normalization contract for WP3 output

Accept CSV/GeoJSON/GeoPackage or equivalent source, preserving original evidence. WP5 can normalize to these tables; the columns below are an interface, not an instruction that WP3 must use a particular GIS algorithm.

| Table | Required logical fields |
|---|---|
| Group roster | group ID, house ID, scenario/partition ID where applicable, membership method/evidence |
| Supply sites | site ID, latitude, longitude, proposed supply basis, access/land/terrain evidence, feasibility status |
| Network cases | case ID, group ID, site ID, topology STAR/MST, route basis, supply node ID, explicit rating hypothesis |
| Network nodes | case ID, node ID, node type (supply/house/junction), coordinates, house ID where applicable |
| Branches | case ID, branch ID, endpoint IDs, base length m, length method and source, conductor assumption or unknown |
| Site and route evidence | ID, evidence reference/date, limitation, physical or hypothetical status |

Gate checks: all house IDs resolve to frozen inputs; each group contains 5–15 distinct households; all-35 partitions cover each exactly once; exactly one supply root per independent LV network; no direct tie between independent transformer secondaries; edges finite and positive with no duplicates, graph connected and acyclic; all household nodes connected; no excluded northern assets; same group and supply site in controlled STAR/MST pairs; explicit route and conductor provenance; distinguish geometric edge distance from surveyed route. A geometric MST over household/root nodes is a baseline; any route-constrained branched alternative must be named as such, not automatically a minimum tree. Derive downstream household sets and peak coincidence from frozen 2025 profiles. Intermediate poles/junctions may be explicit when evidence exists. No silent deletion of unmatched or nonconvergent cases.

## B3: Electrical model preparation

Reuse `geographic_pandapower_v1/topology.py` distance and tree primitives only where applicable, not its old northern-assignment path or aggregate/scaled demand. Reuse Study A per-house time-series mapping and existing fixed-hardware/AC-aware tools. Begin with load-only and controlled fixed hardware across STAR/MST for each matched group/site; compare cable length, longest electrical route, downstream coincident load, min/max voltage, thermal loading, losses, infeasible hours, and inverter siting. The 5 kVA transformer is an initial planning hypothesis, not a universal constraint or rating decision. Keep source PF .95/.98/1, route factors 1/1.3/1.6 applied to the declared base route only, .95–1.05 pu main limits, .97–1.03 optional sensitivity, 20% physical SOC, cyclic chronology, night Q off, zero-export/no-grid-charging historical baseline; confirm conductor and upstream supply basis before AC. Do not double-apply route detour factors to a route already scaled. Candidate supply is conditional; MV supply and protection must be evaluated before implementation.

## B4: Comparative sizing and robustness

Reuse original 6,840-task archive and 1,255 distinct designs as equipment candidate pool, not as evidence of new topology feasibility. Compare matched total hardware first to isolate spatial/connection effects; recompute dispatch for exact cohort traces and architecture. Then evaluate architecture-specific discrete sizing where new constraints change the investment decision. Apply common time samples, followed by full 8,760-hour reference/severe runs for decision-relevant alternatives; retain failures and only use bounded corrective redispatch when justified. Include reference AC loss sensitivity, energy cost, imports, SS, DC curtailment, battery throughput, voltage/thermal margins; keep unknown cable/civil/transformer/site/protection/metering costs distinct and develop evidence-backed cost scenarios with WP2/WP3. No fixed arbitrary case cap. No unapproved islanding, critical-load fractions, or physical interconnection.

## B5: Integration

WP1 resilience, WP2 economic/regulatory and WP4 inverter/protection evidence enter as reviewed extensions, not silent changes to frozen inputs. Compare B against A with matched households and C only when Site A alternatives are ready. Keep source, configuration, executable Python and results manifests versioned. Figures from actual Python-generated result tables only.

**Current state, 27 November:** B0 passed; B1 geometry and gross screen passed exact replay qualification (454 groups, 36 partitions, 1,573 sites, 3,146 cases). B2 geometric node/edge tables generated, not surveyed or physically approved. [B1 qualification receipt](B1_QUALIFICATION_3124248027_RECEIPT.json), [B3 electrical basis](B3_ELECTRICAL_PREPARATION.md), [load-only pilot](B3_LOAD_ONLY_PILOT.md) and [Study B walkthrough stages 19–20](../../professor_walkthrough/19_StudyB_Spatial_Groups_and_Siting/) describe the progress. Figures 50–54 verified and published. B3 completed identical bounded replay 3124340971: 5,928 sampled points, 5,767 converged, 2,645 passed. [Completed receipt](B3_COMPLETE_3124340971_RECEIPT.json), [paired qualification](B3_COMPLETE_AND_QUALIFICATION.md) and [next decision gate](B3_TO_B4_DECISION_GATE.md). Pipeline 3124486343 submitted for point-level qualification and Python figures 55–58. No annual AC or new LP. Team alternatives remain separate.

**Current state, 28 November:** B3 point-level qualification complete (2,964 matched topology and 2,964 conductor comparisons), signed source archive verified and committed. Figures 55–58 originals generated; 55/58 layout corrections submitted. Index remains 54. [B3 paired receipt](B3_PAIRED_3124486343_RECEIPT.json), [B3.1 methodology](B31_TRANSFORMER_CONDUCTOR_METHOD.md). Pipeline 3127147250 submitted for 5/10 kVA and conductor sensitivity, with 14,820 new AC solves, 5,928 archived and 2,964 exact layout aliases. No new sensitivity results or annual AC yet.


B3.1 qualified and figures 59–63 published. [B4 pilot method](B4_EXACT_COHORT_PILOT_METHOD.md); pipeline 3127281806 submitted, results pending.


## Independently qualified B4.1, 29 November 2026

Pipeline 3129092070 and qualification pipeline 3129235856 (job 18466868319) passed. 10,864 new placement AC solves all converged; 252 head regressions passed within 1e-7 absolute units. Qualification used no new AC or LP. Maximum active power balance residual 0.0000266016223156 kW. Original head 4,223/5,432 (77.74%); middle 3,546/5,432 (65.28%, correcting earlier 64.58%); end 2,129/5,432 (39.19%). All-LV voltage check middle 3,445/5,432 (63.42%), end 2,129/5,432. Household-only criterion misses 101 middle points. Middle rescued 73 and lost 750; end rescued 2 and lost 2,096. All-LV overvoltage flags middle 1,813, end 3,178; undervoltage 1,123 and 1,158; transformer overload 15 each, no line overload or reverse export. Flags overlap. These are fixed-P, Q=0, matched diagnostic points at three exact cohorts, not annual rates, site approval, independent population samples or grounds to reject hardware. Middle and end remain candidates for controlled Q/P and annual analysis. Prioritize actual B4 hourly archive recovery and loss-aware chronological operation; no repeat of the 18 LPs merely to recover artifacts.

[Next gate](B42_CONTROL_AND_ANNUAL_ENTRY_GATE.md).

## B4.2 entry, 29 November 2026

[Bounded control method](B42_CONTROL_METHOD.md), [runner pipeline 3129286495](https://gitlab.com/KKhan02/resilient-energy-systems/-/pipelines/3129286495). Fixed signed P, 72 uniform AAC1/0 configs, head/middle/end, Q0, local Volt-Var and coordinated Q at .25/.48; no new annual AC or LP. Source/preflight gate and original artifact access attempt submitted. No results claimed. B4.1 revised active figures 69/70 and 2/2 synthetic recovery tests verified.

B4.2 initial preflight stopped before AC on exact floating-point equality. Corrected [pipeline 3129293138](https://gitlab.com/KKhan02/resilient-energy-systems/-/pipelines/3129293138) restores signed B4.1 input tolerance and adds three tests; original artifact recovery stays in pipeline 3129286495. [Annual input qualification](B43_ANNUAL_INPUT_QUALIFICATION.md) prepared, not executed. No new numerical findings.

## B4.2 completed runner evidence, 29 November

Pipeline 3129293138 passed; 171 matched configuration-hours, 513 Q0 regressions, 2565 policy rows, 9944 recorded nonzero probes. [Signed receipt](B42_RUN_3129293138_RECEIPT.json) and [compact archive](outputs/b42_2026-11-29/B42_COMPACT.zip) stored and authenticated. Independent compact qualification and figures 72–75 submitted [pipeline 3129320279](https://gitlab.com/KKhan02/resilient-energy-systems/-/pipelines/3129320279). Raw probes retained in original CI artifacts; no annual claims. Original annual recovery returned HTTP404; user download of intact original job 18455507142 artifact required. No optimization repeat.

## B4.2 qualification and B4.3 entry

B4.2 compact-only qualification passed: 171 selected configuration-hours, 513 Q0 regressions, 2565 matched policy points; max balance residual 0.000010125155226609062 kW and max settled local residual 0.0012294391330334165 kVAr. Q0/local .25/local .48/coordinated .25/coordinated .48 passes 420/430/427/432/432 of 513; all preserve original sampled passes. Coordinated ratio overlap both430, only .25=2, only .48=2, neither79. Positive solar: Q0 267/297 and both coordinated 279/297. Zero solar: all policies153/216; 63 of 81 residual failed points (77.78%) for either coordinated policy. Zero-solar Q0 flags 33 under and 54 overvoltage, overlapping, no thermal or reverse export flags. These sampled failures require bidirectional P constraints (lower and upper) and chronological SOC-aware operation, not indiscriminate additional discharge. Local .25 settles296/297 positive-solar, .48 settles285/297; 216 zero-solar Q-off points are not controller settlement tests. Coordinated .48 two incomplete searches; selected feasible results remain finite-probe diagnostics, not continuous feasibility proof. Raw 9944 probe rows are reported but not independently accessed. No new AC/LP.
Figures 72–75 verified. [Annual entry plan](B43_ANNUAL_VALIDATION_ENTRY_PLAN.md) prepared, not executed; requires original annual ZIP.

## B4.3 executable entry

[Annual head-Q0 replay runner](run_b43_head_q0_annual.py) and [tests](test_b43_head_q0_annual.py) committed. Plan-only [pipeline 3129362622](https://gitlab.com/KKhan02/resilient-energy-systems/-/pipelines/3129362622) submitted; no AC or LP. Actual replay requires original recovered archive and B1 geometry; --houses 5, 10 or 15, one eight-case batch per run. Original annual ZIP remains blocked. Tests not yet confirmed.

## Original annual artifact recovered

User-provided original ZIP authenticated in chat: all 18 trajectories and 22 signed CSV hashes, local physical checks and frozen source fingerprint/port checks passed. [Recovery receipt](B4_ORIGINAL_ARTIFACT_RECOVERY_RECEIPT_2026-11-29.json). [B4.3 plan receipt](B43_PLAN_3129362622_RECEIPT.json): 4/4 tests passed, 24 case-years. Recovered binary must be transferred to `outputs/b4_2026-11-28/B4_VERIFIED_ANNUAL_TRAJECTORIES.zip` before actual runner qualification/AC; no reoptimization necessary. No new AC/LP.
