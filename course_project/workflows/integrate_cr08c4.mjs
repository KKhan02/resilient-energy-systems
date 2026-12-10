import fs from 'node:fs';
import crypto from 'node:crypto';
import path from 'node:path';
const sources=[
  [
    "annual",
    "course_project/results/cr07b_screen_2026-12-10/annual_reserve_energy.csv",
    "eb0b1c60f7b07ccafb2e697a35a3ad6a1abf5e847e50a9e7344e5f22767ef473",
    67262
  ],
  [
    "hold",
    "course_project/results/cr07b_screen_2026-12-10/portfolio_hold_comparison.csv",
    "2a18aad71fcd80bed597d129c5e1165dc2db7f18909fe7caa1c35f830cf9d0a2",
    10801
  ],
  [
    "energy",
    "course_project/results/cr06b_pipeline_3174857931/summary.csv",
    "7e8a7175056e58855178da336a18acb11fa7a2c7b6c6e07cab0fe8d0f9553e71",
    68949
  ],
  [
    "final",
    "course_project/results/cr08c3_integrated_2026-12-10/portfolio_integrated.csv",
    "c366598004841f40af67fa1ceb1ef4c55d0b87911e64ac5b3770865942823563",
    12505
  ],
  [
    "plan",
    "course_project/config/CR08A_PLAN.json",
    "d63d476c37b2bebc0b88cb035f5dc4f56d1923ef7531228494a281fde0615a98",
    29294
  ]
];
function integrate(input){
const req=(x,m)=>{if(!x)throw Error(m)},n=x=>{req(x!==""&&Number.isFinite(+x),"numeric "+x);return +x},near=(x,y,t=1e-6)=>Math.abs(x-y)<=t,sum=(r,k)=>r.reduce((s,x)=>s+n(x[k]),0);
function parse(s){let [h,...r]=s.trim().split(/\r?\n/).map(x=>x.split(",").map(y=>y.replace(/^"|"$/g,"")));return r.map(x=>{req(x.length===h.length,"CSV width");return Object.fromEntries(h.map((k,i)=>[k,x[i]]))})}
const a=parse(input.annual),e=parse(input.energy),h=parse(input.hold),f=parse(input.final),plan=JSON.parse(input.plan);
const key=x=>[x.cohort,x.geometry,x.condition,x.reserve_pct,x.mode,x.policy].join("|"),idx=(r,k)=>{let m=new Map(r.map(x=>[k(x),x]));req(m.size===r.length,"unique");return m};
req(a.length===160&&e.length===160&&h.length===48&&f.length===40&&plan.cases.length===10,"coverage");
const em=idx(e,key),am=idx(a,key);
const t=a.map(x=>{let y=em.get(key(x));req(y&&y.source_member_sha256===x.source_member_sha256&&n(y.modules)===n(x.modules)&&n(y.kva)===n(x.kva)&&n(y.events)===8737&&n(x.annual_hours)===8760&&n(x.converged_hours)===8760&&near(n(x.mean_gfm_ens_kwh),n(y.gfm_mean_ens_kwh))&&near(n(x.lossless_import_kwh),n(y.normal_import_kwh))&&near(n(x.lossless_export_kwh),n(y.normal_export_kwh)),"candidate parity "+key(x));return {...x,normal_withdrawal_kwh:y.normal_withdrawal_kwh,nominal_capacity_kwh:5.12*n(x.modules),nominal_discharge_cycles:n(y.normal_withdrawal_kwh)/(5.12*n(x.modules)),start_below_reserve_events:y.start_below_reserve_events,mean_continuous_full_hours:y.gfm_mean_continuous_full_hours,worst_continuous_full_hours:y.gfm_worst_continuous_full_hours,energy_event_member_sha256:y.event_member_sha256}});
const tm=idx(t,key);
const pairs=t.filter(x=>x.mode==="RELEASE").map(r=>{let b=tm.get(key({...r,mode:"HOLD"}));req(b&&b.modules===r.modules,"same reserve hardware");return {cohort:r.cohort,geometry:r.geometry,condition:r.condition,reserve_pct:r.reserve_pct,policy:r.policy,modules:r.modules,hold_failed_hours:b.hard_failed_hours,release_failed_hours:r.hard_failed_hours,failed_hours_avoided:n(b.hard_failed_hours)-n(r.hard_failed_hours),hold_mean_ens_kwh:b.mean_gfm_ens_kwh,release_mean_ens_kwh:r.mean_gfm_ens_kwh,mean_ens_penalty_kwh:n(r.mean_gfm_ens_kwh)-n(b.mean_gfm_ens_kwh),hold_full_events:b.gfm_full_24h_events,release_full_events:r.gfm_full_24h_events,hold_mean_prefix_h:b.mean_continuous_full_hours,release_mean_prefix_h:r.mean_continuous_full_hours,hold_cycles:b.nominal_discharge_cycles,release_cycles:r.nominal_discharge_cycles,release_minus_hold_import_lower_kwh:n(r.pcc_import_lower_kwh)-n(b.pcc_import_upper_kwh),release_minus_hold_import_upper_kwh:n(r.pcc_import_upper_kwh)-n(b.pcc_import_lower_kwh),hold_start_below_reserve_events:b.start_below_reserve_events,release_start_below_reserve_events:r.start_below_reserve_events}});
const holdPairs=t.filter(x=>x.mode==="HOLD"&&x.reserve_pct!=="20").map(r=>{let b=tm.get(key({...r,reserve_pct:"20"}));req(b&&b.modules===r.modules,"hold pair");return {cohort:r.cohort,geometry:r.geometry,condition:r.condition,reserve_pct:r.reserve_pct,policy:r.policy,modules:r.modules,base_failed_hours:b.hard_failed_hours,hold_failed_hours:r.hard_failed_hours,failed_hours_delta:n(r.hard_failed_hours)-n(b.hard_failed_hours),base_mean_ens_kwh:b.mean_gfm_ens_kwh,hold_mean_ens_kwh:r.mean_gfm_ens_kwh,mean_ens_avoided_kwh:n(b.mean_gfm_ens_kwh)-n(r.mean_gfm_ens_kwh),base_cycles:b.nominal_discharge_cycles,hold_cycles:r.nominal_discharge_cycles,import_delta_lower_kwh:r.delta_import_lower_kwh,import_delta_upper_kwh:r.delta_import_upper_kwh,base_full_events:b.gfm_full_24h_events,hold_full_events:r.gfm_full_24h_events}});
function members(p){return t.filter(x=>x.condition===p.condition&&x.policy===p.policy&&(x.cohort.startsWith(p.assignment+"_")||x.cohort==="SHARED_92395"&&x.geometry===p.shared_92395_geometry))}
const portfolio=h.map(p=>{let g=members(p).filter(x=>x.mode==="HOLD"&&x.reserve_pct===p.reserve_pct);req(g.length===5&&sum(g,"modules")===n(p.battery_modules)&&sum(g,"hard_failed_hours")===n(p.hard_failed_territory_hours)&&near(sum(g,"mean_gfm_ens_kwh"),n(p.mean_gfm_ens_kwh))&&near(sum(g,"pcc_import_upper_kwh"),n(p.pcc_import_upper_kwh)),"hold portfolio parity");return {...p,nominal_capacity_kwh:5.12*n(p.battery_modules),withdrawal_kwh:sum(g,"normal_withdrawal_kwh"),nominal_discharge_cycles:sum(g,"normal_withdrawal_kwh")/(5.12*n(p.battery_modules)),zero_full_coverage_territories:g.filter(x=>n(x.gfm_full_24h_events)===0).length,community_full_24h_upper_count:Math.min(...g.map(x=>n(x.gfm_full_24h_events)))}});
const selected=[];
for(let assignment of ["A0","A1"])for(let geometry of ["star","mst"])for(let condition of ["REFERENCE","SEVERE"])for(let policy of ["SURPLUS_EXPORT","MATCHED_ZERO_EXPORT"]){
let ff=f.find(x=>x.assignment===assignment&&x.geometry===geometry&&x.condition===condition&&x.variant===(policy==="SURPLUS_EXPORT"?"BESS_EXPORT":"BESS_ZERO"));
let ss=plan.cases.filter(x=>x.cohort.startsWith(assignment+"_")||x.cohort==="SHARED_92395"&&x.geometry===geometry);
let g=ss.map(s=>tm.get(key({cohort:s.cohort,geometry:s.geometry,condition,policy,reserve_pct:s.selected_reserve_pct,mode:s.selected_mode})));
req(ff&&g.length===5&&g.every(Boolean)&&sum(g,"modules")===n(ff.modules),"frozen keys");
selected.push({assignment,geometry,condition,policy,candidate_failed_territory_hours:sum(g,"hard_failed_hours"),final_failed_territory_hours:ff.failed_territory_hours,candidate_mean_ens_kwh:sum(g,"mean_gfm_ens_kwh"),final_mean_ens_kwh:ff.mean_outage_ens_kwh,candidate_import_lower_kwh:sum(g,"pcc_import_lower_kwh"),candidate_import_upper_kwh:sum(g,"pcc_import_upper_kwh"),final_import_kwh:ff.import_kwh,candidate_cycles:sum(g,"normal_withdrawal_kwh")/(5.12*n(ff.modules)),final_cycles:ff.cycles,modules:ff.modules,final_scope:"FROZEN_CR08_QUALIFIED;_CANDIDATE_COMPARISON_ONLY"});
}
req(pairs.length===40&&holdPairs.length===80&&portfolio.length===48&&selected.length===16,"output counts");
const encode=r=>{let h=Object.keys(r[0]);return h.join(",")+"\n"+r.map(x=>h.map(k=>{let v=String(x[k]??"");req(!/[,\r\n"]/.test(v),"CSV output");return v}).join(",")).join("\n")+"\n"};
return {tables:{"candidate_reserve.csv":encode(t),"release_vs_hold.csv":encode(pairs),"hold_vs_r20.csv":encode(holdPairs),"portfolio_hold.csv":encode(portfolio),"frozen_candidate_vs_final.csv":encode(selected)},counts:{candidate:t.length,release:pairs.length,hold:holdPairs.length,portfolio:portfolio.length,frozen:selected.length},results:{release_improves:pairs.filter(x=>x.failed_hours_avoided>0).length,release_ens_penalty:pairs.filter(x=>x.mean_ens_penalty_kwh>1e-8).length,release_zero_export_reference_r60:pairs.filter(x=>x.policy==="MATCHED_ZERO_EXPORT"&&x.condition==="REFERENCE"&&x.reserve_pct==="60"),hold_failure_increase:holdPairs.filter(x=>x.failed_hours_delta>0).length,hold_ens_reduction:holdPairs.filter(x=>x.mean_ens_avoided_kwh>1e-8).length,frozen:selected.filter(x=>x.geometry==="star"&&x.policy==="MATCHED_ZERO_EXPORT")}}
}
const root=process.argv[2]||'.',out=process.argv[3];if(!out)throw Error('Usage: node integrate_cr08c4.mjs repository_root fresh_output_dir');const input={};for(const [id,file,sha,bytes] of sources){const b=fs.readFileSync(path.join(root,file));if(b.length!==bytes||crypto.createHash('sha256').update(b).digest('hex')!==sha)throw Error('source integrity '+file);input[id]=b.toString('utf8');}const r=integrate(input);fs.mkdirSync(out,{recursive:false});for(const [name,data] of Object.entries(r.tables))fs.writeFileSync(path.join(out,name),data,{flag:'wx'});console.log(JSON.stringify(r.counts));
