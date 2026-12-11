// Independent chronological replay for WP4.6c.2. Run from repository root with Node.js.
import {execFileSync} from "node:child_process";
const ref="f1c60acf637dfbaba58ba5e88599d11e19a962c0",b="case1/studies/independent_work_packages/2026-12-06/",o="wp4_practical_feedback_2026-12-11/pipeline_3186355114/",specs=[
  [
    "f1c60acf637dfbaba58ba5e88599d11e19a962c0",
    "wp4_practical_feedback_2026-12-11/pipeline_3186355114/new_points.csv"
  ],
  [
    "f70a843cbd19b640f8077aa1eed1e64fb56d663e",
    "wp4_combined_local_bias_m2/pipeline_3181186461/new_points.csv"
  ],
  [
    "c712f29a6e3432022a763f9aaf552421b90ed79d",
    "wp4_sensor_loss_m2/pipeline_3181046600/new_points.csv"
  ],
  [
    "511cfd7040500ef34d2205cd6450e6f849f90cb3",
    "wp4_zero_command_chronological_m2/pipeline_3180840257/new_points.csv"
  ],
  [
    "997c3fa31f1ad23541eeda736cbd4ead28307ba0",
    "wp4_local_override_m2/pipeline_3180393418/new_points.csv"
  ],
  [
    "a476522a90a7cb6ec493f9eb047fcc3b30b9fc2f",
    "wp4_guarded_margin_m2/pipeline_3177568996/new_points.csv"
  ],
  [
    "59d7d2b074a3d34805234bf6a2f8fed053971f87",
    "wp4_margin_m2/pipeline_3177496835/new_points.csv"
  ],
  [
    "82146fe7d7d2eb37574e5e2fabad9600c8848ad6",
    "wp4_bias_m2/pipeline_3178862857/new_points.csv"
  ],
  [
    "a38953fee70ebf6dc2f5e454c24b69d9f5330460",
    "wp4_actuation_delay_m2/pipeline_3179182573/new_points.csv"
  ],
  [
    "3b3745adeefb76464027fe5924f5e415c6588f79",
    "wp4_observation_delay_m2/pipeline_3180142361/new_points.csv"
  ],
  [
    "9102b15d7badc33f95b9648e45d407764b866dad",
    "wp4_measured_night_controller/pipeline_3174055987/oracle.csv"
  ],
  [
    "a74967083bbc08ed6391864f795ebf9c90d398cd",
    "wp4_daylight_local_voltvar_m2/pipeline_3174748170/points.csv"
  ],
  [
    "ab4435b1c547236ee826f8f15b371f4cfb94ab4b",
    "wp4_daylight_unity_pf/pipeline_3174568565/counterfactual.csv"
  ]
];
function parse(s){let [h,...ls]=s.trimEnd().split(/\r?\n/);const c=h.split(",");return ls.map(l=>{let a=l.split(",");if(a.length!==c.length)throw Error("CSV width");return Object.fromEntries(c.map((k,i)=>[k,a[i]]))})}
function group(rs,k){let m=new Map();for(let r of rs){let a=m.get(r.timestamp_lst)??[];a.push([+r[k],r]);m.set(r.timestamp_lst,a)}return m}
const get=(m,t,p)=>m.get(t)?.find(x=>Math.abs(x[0]-p)<=1e-10)?.[1];
const eta=.95,eb=Math.sqrt(.95),cap=21.504,window=.8*cap,power=8.610383666211986;
function phy(r,day=false){let q=day?"q0_":"";return {status:r[q+"status"],ok:r[q+"ac_feasible"]==="True",min:+r[q+"min_v_pu"],max:+r[q+"max_v_pu"],tr:+r[q+"max_trafo_pct"],line:+r[q+"max_line_pct"],loss:+r[q+"loss_kw"],vs:[+r.v_PCC,+r.v_H01,+r.v_H06]}}
function strict(w){return w.status==="CONVERGED"&&w.ok&&w.min>=.95&&w.max<=1.05&&w.tr<=100&&w.line<=100}
function severity(w){return Math.max(0,.95-w.min,w.max-1.05)+Math.max(0,w.tr/100-1,w.line/100-1)}
function obs(w,full,bias){let a=w.vs.filter((_,i)=>full||i!==1).map(v=>v+bias),min=Math.min(...a),max=Math.max(...a);return {status:w.status,min,max,tr:w.tr,line:0,ok:min>=.95&&max<=1.05&&w.tr<=100}}
function dayDecision(l,pv,s,q){const direct=Math.min(pv,l/eta,8/eta),ch=Math.min(Math.max(0,pv-direct),power,Math.max(0,window-s)/eb);let limit=Math.min(Math.max(0,s),power,Math.max(0,l/eta-direct)/eb,Math.max(0,8/eta-direct)/eb);if(ch>1e-10)limit=0;let p0=eta*direct,w0=q(p0),use=0,reason="";if(strict(w0)){use=Math.min(limit,Math.max(0,s-.2*cap));let w=use>1e-10?q(p0+eta*eb*use):w0;if(!strict(w)){use=0;reason="DISCRETIONARY_REJECTED"}else reason=use>1e-10?"ABOVE_RESERVE":"DIRECT_OR_RESERVE"}else if(limit<=1e-10)reason="SUPPORT_UNAVAILABLE";else{let w=q(p0+eta*eb*limit);if(!strict(w)){if(severity(w)<severity(w0)){use=limit;reason="PARTIAL_SUPPORT"}else reason="SUPPORT_NOT_IMPROVED"}else{let lo=0,hi=limit;for(let i=0;i<8;i++){let mid=(lo+hi)/2;if(strict(q(p0+eta*eb*mid)))hi=mid;else lo=mid}use=hi;reason="MANDATORY_SUPPORT"}}return {direct,ch,use,reason}}
function nightDecision(l,s,w,t){let limit=Math.min(Math.max(0,s),power,l/(eta*eb),8/(eta*eb));return {direct:0,ch:0,use:w.min<t&&limit>1e-10?limit:0,reason:w.min>=t?"NO_TRIGGER":limit>1e-10?"LOCAL_MAX_SUPPORT":"UNAVAILABLE"}}
async function replay(read,labels){let tables=[];for(let i=0;i<specs.length;i+=3)tables.push(...await Promise.all(specs.slice(i,i+3).map(async([r,f])=>parse(await read(r,f)))));let maps=tables.slice(0,10).map(t=>group(t.filter(r=>r.origin==="NEW_AC"),"request_p_kw")),night=group(tables[10].filter(r=>r.v_PCC!==""),"request_p_kw"),day=group(tables[11],"p_kw"),q0=group(tables[12].filter(r=>r.factor==="M2"),"p_kw"),results=[];
for(let label of labels)for(let threshold of [.95,.951]){let policy=label+"_T"+Math.round(threshold*1000),rows=parse(await read(ref,o+policy+"_annual.csv")),full=label.startsWith("FULL"),bias=label.endsWith("POS")?.001:label.endsWith("NEG")?-.001:0,n=0,checks=0,diffs=0,maxDelta=0,examples=[],initial=0,final=0,iterations=0,finalQueries=0;for(let it=1;it<=10;it++){let s=initial,before=n,recs=[];for(let r of rows){let t=r.timestamp_lst,l=+r.demand_kw,pv=+r.pv_dc_available_kw,ni=pv<=1e-9,start=s;function lookup(p){n++;let z;for(let m of maps){z=get(m,t,p);if(z)return phy(z)}if(ni){z=get(night,t,p);if(z)return phy(z)}else{z=get(day,t,p);if(z){let w=phy(z,true);if(+z.old_q_selected_kvar!==0){let a=get(q0,t,p);if(!a)throw Error("Q0 missing");w.vs=[+a.v_PCC,+a.v_H01,+a.v_H06]}else w.vs=[+z.local_v_pcc,+z.v_H01,+z.v_H06];return w}}throw Error("Missing "+policy+" "+t+" "+p)}
let d,pre,request,reason;if(ni){pre=lookup(0);d=nightDecision(l,s,obs(pre,full,bias),threshold);request=0;reason=d.use>1e-10?d.reason:"SUPERVISORY_COMMAND_ABSENT"}else{d=dayDecision(l,pv,s,p=>obs(lookup(p),true,0));request=d.use;pre=lookup(eta*(d.direct+eb*d.use));reason=d.reason}let pac=eta*(d.direct+eb*d.use);s+=eb*d.ch-d.use;let act=lookup(pac);recs.push({start,s,d,pac,pre,act,ni,request,reason})}
iterations=it;final=s;if(Math.abs(s-initial)<=1e-7){finalQueries=n-before;for(let j=0;j<rows.length;j++){let r=rows[j],x=recs[j];function eq(k,v,tol=1e-8){checks++;let d=typeof v==="number"?Math.abs(+r[k]-v):r[k]===v?0:1;if(!Number.isFinite(d)||d>tol){diffs++;if(examples.length<5)examples.push([r.timestamp_lst,k,r[k],v,d])}if(typeof v==="number"&&Number.isFinite(d))maxDelta=Math.max(maxDelta,d)}
eq("start_physical_soc",(x.start+.2*cap)/cap);eq("physical_soc_fraction",(x.s+.2*cap)/cap);eq("requested_use_kwh",x.request);eq("applied_use_kwh",x.d.use);eq("battery_charge_dc_kw",x.d.ch);eq("battery_discharge_dc_kw",eb*x.d.use);eq("inverter_ac_kw",x.pac);eq("grid_import_kw",Math.max(0,+r.demand_kw-x.pac));eq("curtailed_pv_dc_kw",+r.pv_dc_available_kw-x.d.direct-x.d.ch);eq("override_reason",x.ni?x.d.reason:"DAYTIME",0);eq("decision",x.ni?"SUPERVISORY_COMMAND_ABSENT":x.d.reason,0);eq("applied_reason",x.reason,0);eq("local_query_count",0);eq("pre_local_observed_min_v_pu",obs(x.pre,x.ni?full:true,x.ni?bias:0).min);eq("post_local_observed_min_v_pu",obs(x.act,x.ni?full:true,x.ni?bias:0).min);eq("strict_nominal",strict(x.act)?"True":"False",0);eq("min_v_pu",x.act.min);eq("max_v_pu",x.act.max);eq("max_trafo_pct",x.act.tr,1e-6);eq("max_line_pct",x.act.line,1e-6);eq("loss_kw",x.act.loss);eq("v_PCC",x.act.vs[0]);eq("v_H01",x.act.vs[1]);eq("v_H06",x.act.vs[2]);}break}initial=s}
if(Math.abs(final-initial)>1e-7)throw Error("Cyclic closure");results.push({policy,rows:rows.length,iterations,initial,final,queries:n,finalQueries,checks,diffs,maxDelta,examples})}return results}
const labels=["FULL_ZERO","FULL_POS","FULL_NEG","H01_LOST_ZERO","H01_LOST_POS","H01_LOST_NEG"];
const result=await replay((r,f)=>execFileSync("git",["show",r+":"+b+f],{encoding:"utf8",maxBuffer:64*1024*1024}),labels);
console.log(JSON.stringify(result,null,2));
if(result.some(r=>r.diffs)||result.reduce((a,r)=>a+r.queries,0)!==562254)process.exitCode=1;
