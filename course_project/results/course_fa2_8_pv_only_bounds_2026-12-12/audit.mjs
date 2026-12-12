import {readFileSync} from "node:fs";
const paths=[
  "course_project/source_snapshot/v1/case1/studies/SEEDExchange_StudyA_LocalPreflight_v4/outputs/run_02/fixed_house_to_profile_map.csv",
  "course_project/source_snapshot/v1/case1/studies/SEEDExchange_StudyA_LocalPreflight_v4/outputs/run_02/household_profiles_2025_excel_35.csv",
  "course_project/source_snapshot/v1/Energy Community - San Rafael/pandapower_results_nasa/nasa_hourly_pv_and_load_inputs.csv",
  "course_project/results/cr03a_pipeline_3165454978/annual_summary.csv",
  "course_project/source_snapshot/v1/case1/studies/SEEDExchange_StudyA_v6_LocalRunner/outputs/run_01/input_manifest_v6_2.json"
];
function audit(m,d,w,a,h){
const parse=x=>x.trim().split(/\r?\n/).map(x=>x.split(","));const mm=parse(m),dd=parse(d),ww=parse(w),aa=parse(a),hist=JSON.parse(h), mapping=Object.fromEntries(mm.slice(1).map(x=>[x[0],x[2]])),ix=Object.fromEntries(dd[0].map((x,i)=>[x,i])),wx=Object.fromEntries(ww[0].map((x,i)=>[x,i])),ax=Object.fromEntries(aa[0].map((x,i)=>[x,i]));
if(dd.length!==8761||ww.length!==8761||aa.length!==37)throw Error("row count");for(let j=1;j<dd.length;j++){if(dd[j][0]!==ww[j][0]||dd[j][0]!==new Date(Date.UTC(2025,0,1)+(j-1)*3600000).toISOString().slice(0,19).replace("T"," "))throw Error("clock");}
let results=[],witnesses=[];
for(const row of aa.slice(1).filter(x=>x[ax.modules]==="0")){
const cohort=row[ax.cohort], [as,t]=cohort.split("_"),ids=hist.groups[as==="SHARED"?"A0":as][t],cols=ids.map(x=>ix[mapping[x]]),kva=+row[ax.inverter_limit_kva],panels=+row[ax.panels];if(ids.join(";")!==row[ax.house_ids]||cols.some(x=>!x))throw Error("mapping "+cohort);
let count=0,night=0,peak=0,imports=0,peakimp=0,demand=0,peakNight=null,nightDeficit=0,first=null;
for(let j=1;j<dd.length;j++){
const D=cols.reduce((sum,k)=>sum+Number(dd[j][k]),0),Q=D*Math.sqrt(1/.98**2-1),bound=Math.sqrt(Math.max(0,kva*kva-Q*Q)),av=+ww[j][wx.nasa_pv_dc_kw]/5.22*panels*.435,imp=D-Math.min(D,Math.min(av*.95,kva)),S=Math.hypot(imp,Q),ghi=+ww[j][wx.ALLSKY_SFC_SW_DWN];
if(![D,Q,av,ghi].every(Number.isFinite)||D<0||av<0||ghi<0)throw Error("invalid");
demand+=D;imports+=imp;peak=Math.max(peak,S);peakimp=Math.max(peakimp,imp);
const fail=Q>kva+1e-8||imp>bound+1e-8;if(fail)count++;
if(ghi===0){if(av!==0)throw Error("legacy nonzero at zero GHI");if(fail){night++;nightDeficit+=Math.max(0,D-bound);let v={case:row[ax.case],timestamp:dd[j][0],demand_kw:D,q_kvar:Q,ghi_wh_m2:ghi,pcc_kva:S,rating_kva:kva,local_ac_deficit_kw:Math.max(0,D-bound)};witnesses.push(v);if(first===null)first=v;if(peakNight===null||S>peakNight.pcc_kva)peakNight=v;}}}
if(count!==+row[ax.requested_proxy_violation_hours]||Math.abs(peak-+row[ax.requested_peak_pcc_kva])>1e-8||Math.abs(imports-+row[ax.requested_import_kwh])>1e-7||Math.abs(peakimp-+row[ax.requested_max_import_kw])>1e-8||Math.abs(demand-+row[ax.annual_demand_kwh])>1e-7)throw Error("archive mismatch "+cohort);
results.push({case:row[ax.case],houses:ids.length,rating_kva:kva,legacy_fail_hours:count,zero_ghi_fail_hours:night,zero_ghi_deficit_kwh:nightDeficit,legacy_peak_kva:peak,peak_zero_ghi_witness:peakNight,first,disposition:night?"PROVEN_INFEASIBLE_PV_ONLY_CHANGE":"CORRECTED_FEASIBILITY_UNTESTED"});
}
if(results.length!==9||witnesses.length!==32||results.filter(x=>x.zero_ghi_fail_hours>0).length!==3)throw Error("population");
return {results,witnesses,checks:results.length*5,hourly_case_rows:results.length*(dd.length-1),new_AC:0,new_LP:0};
}
console.log(JSON.stringify(audit(...paths.map(p=>readFileSync(p,"utf8"))),null,2));
