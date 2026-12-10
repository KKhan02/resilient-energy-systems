// CR08C3 reproducible stored-evidence integration. Node.js standard library only.
import fs from 'node:fs';
import crypto from 'node:crypto';
import path from 'node:path';
const base="course_project/results/";
const sources=[
  [
    "annual",
    "cr08c_consolidation_2026-12-10/annual_summary.csv",
    "42965e15a4c2ce9aae6781c95534c92fb5b88ff9576dab0ea67da6a3dcfd5c48",
    35882
  ],
  [
    "portfolio",
    "cr08c_consolidation_2026-12-10/portfolio_summary.csv",
    "da61967985182f538b7be66ee618532f6828ec05ecdf940ef961037dda667ee0",
    6768
  ],
  [
    "economic",
    "cr08c_consolidation_2026-12-10/battery_economics.csv",
    "8679c343d9822f73b8843baf4377d10c096fc7c9001b7e9da9f487947ba682ad",
    25076
  ],
  [
    "energy",
    "cr08c2a_pipeline_3180845929/summary.csv",
    "1b8d0e49330ed4bc9a69dc4790d0faf4090614b852a6abf2d7935ba20b36fcfd",
    43983
  ],
  [
    "monthly",
    "cr08c2a_pipeline_3180845929/monthly.csv",
    "db0df81c164154c14a9ceeb6d35febe83d6b81477d24e9159104980016995836",
    389396
  ],
  [
    "util",
    "cr08c2a_pipeline_3180845929/utilization.csv",
    "3f844fef174a98ae08a79db096f5b5c19970b8fba3ef4a1d2db6cb96f9da6785",
    32377
  ],
  [
    "events",
    "cr08c2b_pipeline_3180918602/event_prefix_summary.csv",
    "7a886d5eae9a9fd29e28d4538aa03581b81761b2baa25ccd6fc54c112282aacc",
    172295
  ],
  [
    "ac",
    "cr08c2b_pipeline_3180918602/trajectory_summary.csv",
    "a8f4bfff629450d144213ff43b6b288736ecbc19e47c0f409b31e30a37c335d5",
    5754
  ]
];
function integrate(input){
const req=(x,m)=>{if(!x)throw Error(m)};
const parse=s=>{let [h,...r]=s.trim().split(/\r?\n/).map(x=>x.split(","));return r.map(x=>{req(x.length===h.length,"CSV width");return Object.fromEntries(h.map((k,i)=>[k,x[i]]))})};
const a=Object.fromEntries(Object.entries(input).map(([k,v])=>[k,parse(v)]));
const n=x=>{req(x!==""&&Number.isFinite(+x),"numeric field "+x);return +x};
const sum=(r,k)=>r.reduce((s,x)=>s+n(x[k]),0);
const k=x=>[x.cohort,x.geometry,x.condition,x.variant].join("|"),pk=x=>[x.assignment,x.geometry,x.condition,x.variant].join("|");
const idx=(r,key)=>{let m=new Map(r.map(x=>[key(x),x]));req(m.size===r.length,"unique keys");return m};
const near=(x,y,t=1e-6)=>Math.abs(x-y)<=t;
req(a.annual.length===100&&a.portfolio.length===40&&a.economic.length===192&&a.energy.length===100&&a.monthly.length===1200&&a.util.length===100&&a.events.length===572&&a.ac.length===100,"source coverage");
const em=idx(a.energy,k),um=idx(a.util,k),am=idx(a.ac,k),anm=idx(a.annual,k),pm=idx(a.portfolio,pk);
idx(a.monthly,x=>k(x)+"|"+x.start_month);idx(a.events,x=>k(x)+"|"+x.start_hour);
const causes=["ENERGY_OR_DC_PORT","INVERTER_KVA","VOLTAGE","LINE_THERMAL","NONCONVERGENT","NO_LOCAL_SOURCE","NONE"];
const territory=a.annual.map(x=>{
let e=em.get(k(x)),u=um.get(k(x)),c=am.get(k(x)),g=a.events.filter(y=>k(y)===k(x)),m=a.monthly.filter(y=>k(y)===k(x));req(e&&u&&c&&g.length===n(c.selected_events)&&m.length===12,"join "+k(x));req(e.source_member_sha256===u.source_member_sha256&&n(e.modules)===n(x.modules)&&n(e.kva)===n(x.kva)&&e.source_annual_feasible.toLowerCase()===x.annual_feasible.toLowerCase()&&near(n(x.pcc_import_kwh),n(u.pcc_import_kwh)),"source parity");req(sum(m,"events")===n(e.events)&&sum(m,"gfm_full_24h_events")===n(e.gfm_full_24h_events),"month count");req(near(m.reduce((s,y)=>s+n(y.events)*n(y.gfm_mean_ens_kwh),0)/n(e.events),n(e.gfm_mean_ens_kwh)),"month ENS");
let best=m.reduce((b,y)=>n(y.gfm_energy_served_pct)>n(b.gfm_energy_served_pct)?y:b),worst=m.reduce((b,y)=>n(y.gfm_energy_served_pct)<n(b.gfm_energy_served_pct)?y:b);
let counts=Object.fromEntries(causes.map(z=>["sample_first_"+z.toLowerCase(),g.filter(y=>y.first_failure===z).length]));req(Object.values(counts).reduce((s,z)=>s+z,0)===g.length,"failure counts");req(counts.sample_first_none===n(c.conditional_ac_full_24h),"sample full");
return {...x,energy_source_member_sha256:e.source_member_sha256,energy_event_member_sha256:e.event_member_sha256,conditional_energy_events:e.events,mean_outage_demand_kwh:e.gfl_mean_ens_kwh,mean_outage_ens_kwh:e.gfm_mean_ens_kwh,energy_served_pct:e.gfm_energy_served_pct,energy_full_24h_events:e.gfm_full_24h_events,energy_full_24h_coverage_pct:e.gfm_full_24h_start_coverage_pct,mean_energy_prefix_h:e.gfm_mean_continuous_full_hours,worst_start_month:worst.start_month,worst_month_energy_served_pct:worst.gfm_energy_served_pct,best_start_month:best.start_month,best_month_energy_served_pct:best.gfm_energy_served_pct,nominal_capacity_kwh:u.nominal_capacity_kwh,cycles:u.equivalent_nominal_discharge_cycles,mean_soc_pct:u.mean_pre_hour_physical_soc_pct,hours_below_reserve:u.hours_below_normal_reserve,hours_at_physical_floor:u.hours_at_physical_floor,sample_events:c.selected_events,sample_full_24h:c.conditional_ac_full_24h,sample_zero_prefix:c.zero_prefix,sample_shortened:c.shortened_vs_energy,sample_mean_prefix_h:c.mean_conditional_prefix_h,...counts}
});
function members(r,p){return r.filter(x=>x.condition===p.condition&&x.variant===p.variant&&(x.cohort.startsWith(p.assignment+"_")||x.cohort==="SHARED_92395"&&x.geometry===p.geometry))}
function aggregate(r){req(r.length===5&&new Set(r.map(x=>x.cohort)).size===5,"five territories");let starts=n(r[0].events);req(r.every(x=>n(x.events)===starts),"equal clocks");let ens=sum(r,"gfm_mean_ens_kwh"),d=sum(r,"gfl_mean_ens_kwh"),counts=r.map(x=>n(x.gfm_full_24h_events));let lo=Math.max(0,counts.reduce((s,x)=>s+x,0)-4*starts),hi=Math.min(...counts);return {start_count:starts,mean_outage_demand_kwh:d,mean_outage_ens_kwh:ens,energy_served_pct:100*(1-ens/d),full_24h_territory_events:counts.reduce((s,x)=>s+x,0),zero_coverage_territories:counts.filter(x=>x===0).length,community_full_24h_lower_count:lo,community_full_24h_upper_count:hi,community_full_24h_lower_pct:100*lo/starts,community_full_24h_upper_pct:100*hi/starts,community_full_24h_exact:lo===hi}}
const monthly=[],portfolio=[];
for(const p of a.portfolio){let e=members(a.energy,p),t=members(territory,p);req(t.length===5&&near(sum(t,"demand_kwh"),n(p.demand_kwh))&&sum(t,"failed")===n(p.failed_territory_hours)&&sum(t,"modules")===n(p.modules),"portfolio electrical parity");let ag=aggregate(e);let m=[];for(let month=1;month<=12;month++){let r=members(a.monthly,p).filter(x=>n(x.start_month)===month),row={assignment:p.assignment,geometry:p.geometry,condition:p.condition,variant:p.variant,start_month:month,...aggregate(r)};m.push(row);monthly.push(row)}req(sum(m,"start_count")===ag.start_count&&near(m.reduce((s,x)=>s+n(x.start_count)*n(x.mean_outage_ens_kwh),0)/ag.start_count,ag.mean_outage_ens_kwh),"portfolio month parity");
let worst=m.reduce((b,x)=>x.energy_served_pct<b.energy_served_pct?x:b),best=m.reduce((b,x)=>x.energy_served_pct>b.energy_served_pct?x:b);
portfolio.push({...p,...ag,worst_start_month:worst.start_month,worst_month_energy_served_pct:worst.energy_served_pct,best_start_month:best.start_month,best_month_energy_served_pct:best.energy_served_pct,nominal_battery_kwh:5.12*n(p.modules),cycles:n(p.modules)>0?n(p.withdrawal_kwh)/(5.12*n(p.modules)):"",sample_events_territory_sum:sum(t,"sample_events"),sample_full_24h_territory_sum:sum(t,"sample_full_24h"),sample_zero_prefix_territory_sum:sum(t,"sample_zero_prefix"),sample_shortened_territory_sum:sum(t,"sample_shortened")})
}
const pmap=idx(portfolio,pk);
const economics=a.economic.map(e=>{let v=e.policy==="EXPORT"?"BESS_EXPORT":"BESS_ZERO",pv=e.policy==="EXPORT"?"PV_ONLY_EXPORT":"PV_ONLY_ZERO";req(["EXPORT","ZERO"].includes(e.policy)||e.policy==="ZERO_EXPORT"||e.policy==="MATCHED_ZERO_EXPORT","policy "+e.policy);let b=pmap.get(pk({...e,variant:v})),s=pmap.get(pk({...e,variant:pv}));req(b&&s&&n(b.modules)===n(e.modules)&&near(n(s.import_kwh)-n(b.import_kwh),n(e.saved_import_kwh)),"economic match");return {...e,pv_only_mean_outage_ens_kwh:s.mean_outage_ens_kwh,bess_mean_outage_ens_kwh:b.mean_outage_ens_kwh,mean_outage_ens_reduction_kwh:s.mean_outage_ens_kwh-b.mean_outage_ens_kwh,pv_only_energy_served_pct:s.energy_served_pct,bess_energy_served_pct:b.energy_served_pct,energy_served_gain_pp:b.energy_served_pct-s.energy_served_pct,annual_failed_territory_hours:b.failed_territory_hours,conditional_community_full_24h_upper_pct:b.community_full_24h_upper_pct}
});
const shortened=a.events.filter(x=>n(x.conditional_ac_full_prefix_h)<n(x.energy_only_full_prefix_h));
req(territory.length===100&&portfolio.length===40&&monthly.length===480&&economics.length===192&&shortened.length===10,"output count");
const encode=r=>{let h=Object.keys(r[0]);return h.join(",")+"\n"+r.map(x=>h.map(z=>{let v=String(x[z]??"");req(!/[,\r\n"]/.test(v),"CSV output escaping");return v}).join(",")).join("\n")+"\n"};
return {tables:{"territory_integrated.csv":encode(territory),"portfolio_integrated.csv":encode(portfolio),"portfolio_monthly.csv":encode(monthly),"economics_resilience.csv":encode(economics),"shortened_witnesses.csv":encode(shortened)},headline:portfolio.filter(x=>x.geometry==="star"&&x.condition==="REFERENCE"&&x.variant==="BESS_EXPORT"),rows:{territory:territory.length,portfolio:portfolio.length,monthly:monthly.length,economics:economics.length,shortened:shortened.length}}
}
const root=process.argv[2]||'.'; const out=process.argv[3]; if(!out)throw Error('Usage: node integrate_cr08c3.mjs repository_root fresh_output_dir');
const input={};for(const [id,file,sha,bytes] of sources){const b=fs.readFileSync(path.join(root,base,file));if(b.length!==bytes||crypto.createHash('sha256').update(b).digest('hex')!==sha)throw Error('source integrity '+file);input[id]=b.toString('utf8');}
const r=integrate(input);fs.mkdirSync(out,{recursive:false});for(const [name,content] of Object.entries(r.tables))fs.writeFileSync(path.join(out,name),content,{flag:'wx'});console.log(JSON.stringify(r.rows));
