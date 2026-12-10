// Independent WP4.6b.6 full cyclic replay, executed 2026-12-10 in GitLab connector.
// Requires the GitLab raw-file tool and text output adapter available in that environment.
// Same independent controller implementation and lookup/replay checks as the qualification.
// To reproduce outside the connector replace read() with git show <ref>:<path> and
// text() with console.log(JSON.stringify(...)); do not change the pinned data or policy.
const p="88036556",b="case1/studies/independent_work_packages/2026-12-06/";
const files=[
["f70a843c","wp4_combined_local_bias_m2/pipeline_3181186461/new_points.csv"],
["c712f29a6e3432022a763f9aaf552421b90ed79d","wp4_sensor_loss_m2/pipeline_3181046600/new_points.csv"],
["511cfd7040500ef34d2205cd6450e6f849f90cb3","wp4_zero_command_chronological_m2/pipeline_3180840257/new_points.csv"],
["997c3fa31f1ad23541eeda736cbd4ead28307ba0","wp4_local_override_m2/pipeline_3180393418/new_points.csv"],
["a476522a90a7cb6ec493f9eb047fcc3b30b9fc2f","wp4_guarded_margin_m2/pipeline_3177568996/new_points.csv"],
["59d7d2b074a3d34805234bf6a2f8fed053971f87","wp4_margin_m2/pipeline_3177496835/new_points.csv"],
["82146fe7d7d2eb37574e5e2fabad9600c8848ad6","wp4_bias_m2/pipeline_3178862857/new_points.csv"],
["a38953fee70ebf6dc2f5e454c24b69d9f5330460","wp4_actuation_delay_m2/pipeline_3179182573/new_points.csv"],
["3b3745adeefb76464027fe5924f5e415c6588f79","wp4_observation_delay_m2/pipeline_3180142361/new_points.csv"],
["9102b15d7badc33f95b9648e45d407764b866dad","wp4_measured_night_controller/pipeline_3174055987/oracle.csv"],
["a74967083bbc08ed6391864f795ebf9c90d398cd","wp4_daylight_local_voltvar_m2/pipeline_3174748170/points.csv"],
["ab4435b1c547236ee826f8f15b371f4cfb94ab4b","wp4_daylight_unity_pf/pipeline_3174568565/counterfactual.csv"]];
function parse(s){const lines=s.trimEnd().split(/\r?\n/),h=lines.shift().split(",");return lines.map(l=>{const a=l.split(",");if(a.length!==h.length)throw Error("CSV width "+a.length+" "+h.length);return Object.fromEntries(h.map((k,i)=>[k,a[i]]))})}
async function read([ref,f]){const r=await tools.mcp__GitLab__get_repository_file_raw({project_id:p,ref,file_path:b+f});return parse(r.result.data.content)}
const tables=[];for(let i=0;i<files.length;i+=4)tables.push(...await Promise.all(files.slice(i,i+4).map(read)));
function group(rows,key){const m=new Map();for(const r of rows){const a=m.get(r.timestamp_lst)??[];a.push([+r[key],r]);m.set(r.timestamp_lst,a)}return m}
const maps=tables.slice(0,9).map(t=>group(t.filter(r=>r.origin==="NEW_AC"),"request_p_kw"));
const night=group(tables[9].filter(r=>r.v_PCC!==""),"request_p_kw"),day=group(tables[10],"p_kw"),q0=group(tables[11].filter(r=>r.factor==="M2"),"p_kw");
const get=(m,t,p)=>m.get(t)?.find(x=>Math.abs(x[0]-p)<=1e-10)?.[1];
const eta=.95,eb=Math.sqrt(.95),cap=21.504,window=.8*cap,power=8.610383666211986;
function physical(r,dayrow=false){const pre=dayrow?"q0_":"";return {status:r[pre+"status"],ok:r[pre+"ac_feasible"]==="True",min:+r[pre+"min_v_pu"],max:+r[pre+"max_v_pu"],tr:+r[pre+"max_trafo_pct"],line:+r[pre+"max_line_pct"],loss:+r[pre+"loss_kw"],vs:[+r.v_PCC,+r.v_H01,+r.v_H06]}}
function strict(w){return w.status==="CONVERGED"&&w.ok&&w.min>=.95&&w.max<=1.05&&w.tr<=100&&w.line<=100}
function severity(w){return Math.max(0,.95-w.min,w.max-1.05)+Math.max(0,w.tr/100-1,w.line/100-1)}
function measured(w,mask,bias){const a=w.vs.filter((_,i)=>mask||i!==1).map(v=>v+bias),min=Math.min(...a),max=Math.max(...a);return {status:w.status,min,max,tr:w.tr,line:0,ok:min>=.95&&max<=1.05&&w.tr<=100}}
function dayDecision(l,pv,s,query){const direct=Math.min(pv,l/eta,8/eta),ch=Math.min(Math.max(0,pv-direct),power,Math.max(0,window-s)/eb);let limit=Math.min(Math.max(0,s),power,Math.max(0,l/eta-direct)/eb,Math.max(0,8/eta-direct)/eb);if(ch>1e-10)limit=0;const p0=eta*direct,w0=query(p0);let use=0,reason="";if(strict(w0)){use=Math.min(limit,Math.max(0,s-.2*cap));const w=use>1e-10?query(p0+eta*eb*use):w0;if(!strict(w)){use=0;reason="DISCRETIONARY_REJECTED"}else reason=use>1e-10?"ABOVE_RESERVE":"DIRECT_OR_RESERVE"}else if(limit<=1e-10)reason="SUPPORT_UNAVAILABLE";else{const w=query(p0+eta*eb*limit);if(!strict(w)){if(severity(w)<severity(w0)){use=limit;reason="PARTIAL_SUPPORT"}else reason="SUPPORT_NOT_IMPROVED"}else{let lo=0,hi=limit;for(let i=0;i<8;i++){const mid=(lo+hi)/2;if(strict(query(p0+eta*eb*mid)))hi=mid;else lo=mid}use=hi;reason="MANDATORY_SUPPORT"}}return {direct,ch,use,reason}}
function nightDecision(l,s,query,pre){let use=0,reason="NO_TRIGGER",calls=0;if(pre.min<.95){const limit=Math.min(Math.max(0,s),power,l/(eta*eb),8/(eta*eb));if(limit<=1e-10)reason="UNAVAILABLE";else{let w=query(eta*eb*limit);calls++;if(!strict(w)){if(w.min>pre.min&&w.max<=1.05&&w.tr<=100){use=limit;reason="LOCAL_PARTIAL_SUPPORT"}else reason="NOT_IMPROVED"}else{let lo=0,hi=limit;for(let i=0;i<8;i++){const mid=(lo+hi)/2;calls++;if(strict(query(eta*eb*mid)))hi=mid;else lo=mid}use=hi;reason="LOCAL_MANDATORY_SUPPORT"}}}return {direct:0,ch:0,use,reason,calls}}
const results=[];
for(const label of ["FULL_ZERO","H01_LOST_ZERO","FULL_POS","FULL_NEG","H01_LOST_POS","H01_LOST_NEG"]){
const rows=await read(["f70a843c","wp4_combined_local_bias_m2/pipeline_3181186461/"+label+"_annual.csv"]);
let n=0,missing=0,diffs=0,maxDelta=0,checks=0,examples=[],initial=0,final=0,iterations=0,finalQueries=0;const mask=label.startsWith("FULL"),bias=label.endsWith("POS")?.001:label.endsWith("NEG")?-.001:0;
try{for(let it=1;it<=10;it++){let s=initial;const before=n;let records=[];for(const r of rows){const t=r.timestamp_lst,l=+r.demand_kw,pv=+r.pv_dc_available_kw,isnight=pv<=1e-9;const start=s;
function lookup(p){n++;let z;for(const m of maps){z=get(m,t,p);if(z)return physical(z)}if(isnight){z=get(night,t,p);if(z)return physical(z)}else{z=get(day,t,p);if(z){let w=physical(z,true);if(+z.old_q_selected_kvar!==0){const a=get(q0,t,p);if(!a)throw Error("missing Q0 "+t+" "+p);w.vs=[+a.v_PCC,+a.v_H01,+a.v_H06]}else w.vs=[+z.local_v_pcc,+z.v_H01,+z.v_H06];return w}}missing++;throw Error("missing "+t+" "+p+" "+label)}
const obs=p=>measured(lookup(p),isnight?mask:true,isnight?bias:0);
let d,pre,requested,applied,appliedReason;
if(isnight){pre=lookup(0);d=nightDecision(l,s,obs,measured(pre,mask,bias));requested=0;appliedReason=d.use>1e-10?d.reason:"SUPERVISORY_COMMAND_ABSENT"}else{d=dayDecision(l,pv,s,obs);requested=d.use;pre=lookup(eta*(d.direct+eb*d.use));appliedReason=d.reason}
const pout=eta*(d.direct+eb*d.use);s+=eb*d.ch-d.use;const act=lookup(pout);records.push({start,s,d,pout,act,requested,appliedReason,isnight,pre});
}
iterations=it;final=s;if(Math.abs(s-initial)<=1e-7){finalQueries=n-before;
for(let j=0;j<rows.length;j++){const r=rows[j],x=records[j];function eq(k,v,tol=1e-8){checks++;let diff=typeof v==="number"?Math.abs(+r[k]-v):r[k]===v?0:1;maxDelta=typeof v==="number"?Math.max(maxDelta,diff):maxDelta;if(diff>tol){diffs++;if(examples.length<5)examples.push([r.timestamp_lst,k,r[k],v,diff])}}
eq("start_physical_soc",(x.start+.2*cap)/cap);eq("physical_soc_fraction",(x.s+.2*cap)/cap);eq("requested_use_kwh",x.requested);eq("applied_use_kwh",x.d.use);eq("battery_charge_dc_kw",x.d.ch);eq("battery_discharge_dc_kw",eb*x.d.use);eq("inverter_ac_kw",x.pout);eq("grid_import_kw",Math.max(0,+r.demand_kw-x.pout));eq("override_reason",x.isnight?x.d.reason:"DAYTIME",0);eq("decision",x.isnight?"SUPERVISORY_COMMAND_ABSENT":x.d.reason,0);eq("applied_reason",x.appliedReason,0);eq("local_query_count",x.isnight?x.d.calls:0,0);eq("strict_nominal",strict(x.act)?"True":"False",0);eq("min_v_pu",x.act.min);eq("max_v_pu",x.act.max);eq("max_trafo_pct",x.act.tr,1e-6);eq("max_line_pct",x.act.line,1e-6);eq("loss_kw",x.act.loss);eq("v_PCC",x.act.vs[0]);eq("v_H01",x.act.vs[1]);eq("v_H06",x.act.vs[2]);}
break;}initial=s}
results.push({label,rows:rows.length,iterations,initial,final,queries:n,finalQueries,missing,checks,diffs,maxDelta,examples})}catch(e){results.push({label,error:String(e),queries:n,missing,examples})}
}text(results)
