// WP4.6c frozen-state maximum-support retrospective screen; Node.js, run from git root.
// This core was executed in the connector; local git adapter not executed there.
import {execFileSync} from "node:child_process";
import {writeFileSync} from "node:fs";
const ref="c470eb7d9c0301d9f05c596d75c04b2a0addf8f0",b="case1/studies/independent_work_packages/2026-12-06/",paths=[
  "wp4_combined_local_bias_m2/pipeline_3181186461/new_points.csv",
  "wp4_sensor_loss_m2/pipeline_3181046600/new_points.csv",
  "wp4_zero_command_chronological_m2/pipeline_3180840257/new_points.csv",
  "wp4_local_override_m2/pipeline_3180393418/new_points.csv",
  "wp4_guarded_margin_m2/pipeline_3177568996/new_points.csv",
  "wp4_margin_m2/pipeline_3177496835/new_points.csv",
  "wp4_bias_m2/pipeline_3178862857/new_points.csv",
  "wp4_actuation_delay_m2/pipeline_3179182573/new_points.csv",
  "wp4_observation_delay_m2/pipeline_3180142361/new_points.csv",
  "wp4_measured_night_controller/pipeline_3174055987/oracle.csv"
];
function parse(s){const [h,...ls]=s.trimEnd().split(/\r?\n/);const cols=h.split(",");return ls.map(l=>{const a=l.split(",");if(a.length!==cols.length)throw Error("CSV width");return Object.fromEntries(cols.map((k,i)=>[k,a[i]]))})}
async function calculate(read,paths){const map=new Map();for(let i=0;i<paths.length;i+=3){const ts=await Promise.all(paths.slice(i,i+3).map(read));for(let j=0;j<ts.length;j++){for(const r of ts[j]){if(i+j<9&&r.origin!=="NEW_AC")continue;if(r.v_PCC===""||!Number.isFinite(+r.request_p_kw))continue;const a=map.get(r.timestamp_lst)??[];a.push({...r,source_path:paths[i+j]});map.set(r.timestamp_lst,a)}}}const out=[],detail=[];const cap=21.504,eta=.95*Math.sqrt(.95),power=8.610383666211986;for(const mask of ["FULL","H01_LOST"]){const rows=(await read("wp4_combined_local_bias_m2/pipeline_3181186461/"+mask+"_ZERO_annual.csv")).filter(r=>r.night==="True");if(rows.length!==4353||new Set(rows.map(r=>r.timestamp_lst)).size!==4353)throw Error("night rows");for(const bias of [-.001,0,.001])for(const threshold of [.95,.951]){let n=0,uv=0,nonuv=0,energy=0,applied=0,nonuvEnergy=0,belowReserve=0,unavailable=0,hit=0,pass=0,fail=0,missing=0,maxDelta=0;for(const r of rows){if(+r.pre_local_observed_min_v_pu+bias>=threshold)continue;n++;let trueuv=+r.pre_local_physical_min_v_pu<.95;uv+=+trueuv;nonuv+=+!trueuv;const s=Math.max(0,(+r.start_physical_soc-.2)*cap);const use=Math.min(s,power,+r.demand_kw/eta,8/eta);const cmd=eta*use;energy+=use;applied+=+r.applied_use_kwh;nonuvEnergy+=trueuv?0:use;belowReserve+=+(s-use<.2*cap-1e-8);unavailable+=+(use<=1e-10);const matches=(map.get(r.timestamp_lst)??[]).filter(x=>Math.abs(+x.request_p_kw-cmd)<=1e-8);let status="MISSING";let w=matches[0];if(w){hit++;const checks=matches.map(w=>w.status==="CONVERGED"&&w.ac_feasible==="True"&&+w.min_v_pu>=.95&&+w.max_v_pu<=1.05&&+w.max_trafo_pct<=100&&+w.max_line_pct<=100);if(checks.some(x=>x!==checks[0]))throw Error("cache conflict "+r.timestamp_lst);status=checks[0]?"PASS":"FAIL";pass+=+checks[0];fail+=+!checks[0];maxDelta=Math.max(maxDelta,Math.abs(+w.request_p_kw-cmd));}else missing++;detail.push({mask,bias,threshold,timestamp:r.timestamp_lst,true_uv:trueuv,start_soc:+r.start_physical_soc,demand_kw:+r.demand_kw,requested_stored_kwh:use,requested_ac_kw:cmd,parent_applied_kwh:+r.applied_use_kwh,archive_status:status,archive_p_kw:w?.request_p_kw??"",archive_min_v_pu:w?.min_v_pu??"",archive_max_v_pu:w?.max_v_pu??"",archive_trafo_pct:w?.max_trafo_pct??"",archive_line_pct:w?.max_line_pct??"",archive_path:w?.source_path??""});}out.push({mask,bias,threshold,trigger:n,true_uv:uv,non_uv:nonuv,requested_stored_kwh:energy,parent_applied_on_trigger_kwh:applied,non_uv_requested_kwh:nonuvEnergy,end_below_reserve:belowReserve,unavailable,hit,pass,fail,missing,max_match_delta_kw:maxDelta});}}return {out,detail,unique_point_timestamps:map.size}}
function csv(a){const h=Object.keys(a[0]);return h.join(",")+"\n"+a.map(r=>h.map(k=>String(r[k])).join(",")).join("\n")+"\n"}
const result=await calculate(async f=>parse(execFileSync("git",["show",ref+":"+b+f],{encoding:"utf8",maxBuffer:64*1024*1024})),paths);
const prefix=process.argv[2]??"one_shot_reproduced";
writeFileSync(prefix+"_summary.csv",csv(result.out));writeFileSync(prefix+"_events.csv",csv(result.detail));
console.log(JSON.stringify({scenarios:result.out.length,events:result.detail.length,unique_point_timestamps:result.unique_point_timestamps}));
