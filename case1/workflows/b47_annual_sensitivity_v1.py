"""B47 annual validation of six decision-relevant fixed-dispatch variants."""
import argparse,base64,io,json,zipfile
from pathlib import Path
import numpy as np
import pandas as pd
from case1.workflows import b43_corrective_diagnostics_v1 as d
q=d.q
ac=d.ac
check=d.check
sha=d.sha
ROOT=d.ROOT
PLAN={f"{m}_{v}":(m,v,pf,rf) for m in (13,21,23) for v,pf,rf in (("PF095",.95,1.),("ROUTE16",.98,1.6))}
HASHES={10:"882100c386aec214a61bb596ddb530292fb0f39e9ceb10f30b510e478b941a16",15:"87fc921c586993b4f2e3541ab5323778429c8088887e86b220bd05eea0ded0f8"}

def run(b1,archive,out,option):
    check(option in PLAN,"Bounded six-case plan")
    out=d.safe_output(out);out.mkdir(parents=True,exist_ok=False)
    m,label,pf,rf=PLAN[option];cid=f"B43_Q0_{m:02d}"
    n=10 if m==13 else 15
    source=ROOT/d.DIR/f"outputs/b47_2026-12-01/B47_N{n}.zip"
    check(sha(source.read_bytes())==HASHES[n],"Signed B47 archive")
    with zipfile.ZipFile(source) as z:
        check(z.testzip() is None,"B47 CRC")
        rec=json.loads(z.read("receipt.json"))
        for k,h in rec["output_sha256"].items():check(sha(z.read(k))==h,"B47 member "+k)
        points=pd.read_csv(io.BytesIO(z.read("points.csv")))
        configs=pd.read_csv(io.BytesIO(z.read("configurations.csv")))
    check(rec["status"]=="B47_SAMPLED_FIXED_DISPATCH_ONLY" and rec["house_count"]==n,"Screening identity")
    test=points[points.pair.eq(cid)&points.variant.eq(label)].set_index("hour_index")
    cs=configs[configs.pair.eq(cid)&configs.variant.eq(label)]
    check(len(cs)==1 and len(test)>0 and test.index.is_unique and test.converged.all(),"Screening coverage")
    sc=cs.iloc[0]
    table=pd.read_csv(ROOT/d.DIR/"B43_COMPLETE_ANNUAL_SUMMARY.csv").set_index("case_year_id")
    check(len(table)==24 and table.index.is_unique,"Original matrix")
    r,t,profiles,head,hm,signed,original,cfg,equip,tariff=d.prepare(b1,archive,out,cid)
    oldcfg,old=d.annual(cid,table)
    severe=f"B43_Q0_{m+1:02d}"
    secfg,sef=d.annual(severe,table)
    for k in ("case_year_id","run_id","case_id","site_id","condition","topology","layout","transformer_kva","pf","route_factor","members","equipment_id","inverter_kva","policy","placement","trajectory_sha256","source_archive_sha256","qualification_sha256","geometry_receipt_sha256","core_sha256"):
        check(cfg[k]==oldcfg[k],"Original identity "+k)
    for k in ("run_id","site_id","topology","layout","transformer_kva","members","equipment_id","inverter_kva","policy","placement","trajectory_sha256"):
        check(oldcfg[k]==secfg[k],"Severe pair identity "+k)
    check(r.house_count==n and r.transformer_kva==5 and r.pf==.98 and r.route_factor==1. and secfg["pf"]==.95 and secfg["route_factor"]==1.6,"Parent conditions")
    for k in ("run_id","site_id","case_id","topology","transformer_kva","equipment_id","trajectory_sha256","policy","placement"):
        check(sc[k]==cfg[k],"B47 identity "+k)
    check(sc.members==r.members and sc.pf==pf and sc.route_factor==rf,"B47 factors/cohort")
    for f in (old,sef):
        for k,v in (("gross_kw","demand_kw"),("inverter_p_kw","inverter_ac_kw"),("pv_dc_available_kw","pv_dc_available_kw"),("battery_soc_usable_kwh","battery_soc_usable_kwh")):
            check(np.allclose(f[k],t[v],atol=1e-10,rtol=0),"Parent trajectory "+k)
        check(pd.to_datetime(f.timestamp).tolist()==pd.to_datetime(t.timestamp_lst).tolist(),"Parent clock")
    for k,v in (("gross_kw","demand_kw"),("inverter_p_kw","inverter_ac_kw"),("pv_dc_available_kw","pv_dc_available_kw"),("battery_soc_usable_kwh","battery_soc_usable_kwh")):
        check(np.allclose(test[k],t.loc[test.index,v],atol=1e-10,rtol=0),"Sample trajectory "+k)
    r1=q.planner.read_json(ROOT,q.planner.B1,q.planner.PINNED[q.planner.B1])
    g=q.tables(b1,r1)
    no=g["network_nodes"];no=no[no.case_id.eq(r.case_id)]
    en=g["network_branches"];en=en[en.case_id.eq(r.case_id)]
    terr,lengths,_=q.make_territory(no,en,rf,r.layout,r.transformer_kva)
    net,meta=q.net_for(terr,no,"head")
    check(set(meta["loads"])==set(r.members.split(";")),"Cohort")
    check(abs(sum(lengths.values())-float(sc.route_m))<1e-7,"Signed route length")
    cfg.update(option=option,variant=label,pf=pf,route_factor=rf,condition="INDEPENDENT_"+label,source_b47_sha256=HASHES[n],original_annual_archive_sha256=str(table.loc[cid,"archive"]),severe_annual_archive_sha256=str(table.loc[severe,"archive"]),route_m=float(sum(lengths.values())),workflow_sha256=sha(Path(__file__).read_bytes().replace(b"\r\n",b"\n")))
    d.json_new(out/"configuration.json",cfg)
    cp=out/"checkpoints";cp.mkdir();frames=[];solves=0;parity=0
    for start in range(0,8760,168):
        ids=list(range(start,min(start+168,8760)))
        def produce():
            nonlocal solves
            ans=[]
            for i in ids:
                v=t.iloc[i];p=float(v.inverter_ac_kw)
                check(p>=-1e-8 and p<=min(float(r.inverter_kva),float(v.demand_kw))+1e-6,"P bound")
                a=ac.legacy_b(ac.solve_point(net,meta,profiles.iloc[i],pf,max(0.,p),0.,exact_cohort=True),ac.B42,0.);solves+=1
                ans.append(dict(hour_index=i,timestamp=v.timestamp_lst,gross_kw=float(v.demand_kw),inverter_p_kw=p,pv_dc_available_kw=float(v.pv_dc_available_kw),battery_soc_usable_kwh=float(v.battery_soc_usable_kwh),**a))
            return ans
        frame,reused=q.checkpoint(cp/f"block_{start:05d}.csv",ids,cfg,produce)
        check(not reused,"Fresh annual")
        for a in frame.itertuples():
            i=a.hour_index
            if i in test.index:
                d.compare_baseline(a._asdict(),test.loc[i]);parity+=1
        frames.append(frame)
        print(f"B47_ANNUAL_PROGRESS {option} {ids[-1]+1}/8760",flush=True)
    f=pd.concat(frames,ignore_index=True)
    check(solves==8760 and parity==len(test) and f.hour_index.tolist()==list(range(8760)),"Full year and sampled parity")
    check(pd.to_datetime(f.timestamp).tolist()==pd.to_datetime(t.timestamp_lst).tolist(),"Output chronology")
    q.write_new(out/"annual_hourly.csv",f.to_csv(index=False).encode())
    summary=q.summary(f,t,equip,tariff)
    report=dict(status="B47_FIXED_DISPATCH_ANNUAL_COMPLETE",option=option,case_year_id=cid,severe_case_year_id=severe,new_AC_solves=solves,signed_sample_parity=parity,new_LP_solves=0,original_failed_hours=int(table.loc[cid,"failed_hours"]),severe_failed_hours=int(table.loc[severe,"failed_hours"]),original_ac_loss_kwh=float(table.loc[cid,"ac_loss_kwh"]),severe_ac_loss_kwh=float(table.loc[severe,"ac_loss_kwh"]),summary=summary,output_sha256={k:sha((out/k).read_bytes()) for k in ("configuration.json","annual_hourly.csv")},interpretation="Original fixed dispatch and equipment, independently varied PF or route length. Conditional annual AC screening, not causal control or full economic/field validation.")
    d.json_new(out/"receipt.json",report)
    dest=out.parent/(option+"_B47_ANNUAL.zip");check(not dest.exists(),"Fresh archive")
    with zipfile.ZipFile(dest,"w",zipfile.ZIP_DEFLATED,compresslevel=9) as z:
        for k in ("configuration.json","annual_hourly.csv","receipt.json"):z.write(out/k,k)
    with zipfile.ZipFile(dest) as z:check(z.testzip() is None,"CRC")
    raw=dest.read_bytes();s=base64.b64encode(raw).decode()
    print("B47_ANNUAL_RECEIPT "+json.dumps(report,allow_nan=False),flush=True)
    print("B47_ANNUAL_ARCHIVE "+sha(raw)+" "+str(len(raw)),flush=True)
    check(len(s)<=2200000,"Transport cap; artifact retained")
    chunks=[s[i:i+4000] for i in range(0,len(s),4000)]
    for i,c in enumerate(chunks):print(f"B47_ANNUAL_CHUNK {i+1}/{len(chunks)} {c}",flush=True)

if __name__=="__main__":
    a=argparse.ArgumentParser(description=__doc__);a.add_argument("--b1",type=Path,required=True);a.add_argument("--archive",type=Path,required=True);a.add_argument("--out",type=Path,required=True);a.add_argument("--option",choices=sorted(PLAN),required=True);x=a.parse_args();run(x.b1.resolve(),x.archive.resolve(),x.out.resolve(),x.option)
