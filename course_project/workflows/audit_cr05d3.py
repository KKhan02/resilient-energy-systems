"""Independent CR05D3 inner-archive readback; no AC or optimization."""
import io,json,zipfile
import numpy as np
import pandas as pd
from diagnose_cr05c2a import checked,req,close,CLOCK,COURSE,sha

def audit_d3(out):
    folder=COURSE/"results/cr05d3_pipeline_3175967445"
    r=checked(folder,"9334a91db0dfa860935c298865332f94c79c2f7115eea07c1cfe3daedf9fd5cd","d18ad13d24f259b1ce7a749fc93e213026e5d7f29f0b46cb0fa94d31cca0efb1")
    req(r["annual_policy_rows"]==525600 and r["prior_d2_readback_rows"]==700800 and r["new_AC"]==71073 and r["reused_AC"]==454527 and r["new_LP"]==0,"D3 receipt")
    d2=pd.read_csv(folder/"cr05d2_readback.csv")
    req(len(d2)==80 and d2.rows.sum()==700800 and d2.status.eq("PASS").all() and d2.stored_metric_unexplained_failures.eq(0).all(),"D2 inner gate")
    base=COURSE/"results/cr05b_pipeline_3171775693"
    screen=COURSE/"results/cr05c1_pipeline_3171856417"
    checked(base,"2820952061d6cbb11d136619ac363b69a596f74b55e7726aa4c06af8609cfc0e","7ace39e656ce4a87dde7e9d414c78508b95612dec196ee0bbe6f7c74eae309a6")
    checked(screen,"3e0a0334701e4865a5bba11e81d032d4f13de867f3a97ea74a38b20c87e535d2","7f4a9f39a8f9eb778c2ee680a07e4f49fc6f51b1207175de3f5d4d6af0f65bd9")
    q=pd.read_csv(screen/"causal_audit.csv")
    s=pd.read_csv(folder/"summary.csv")
    keys=["cohort","geometry","condition","reserve_pct","mode","policy"]
    cases=[("A0_113699","mapped"),("A0_85398","mapped"),("A1_85398","mapped"),("SHARED_92395","star"),("SHARED_92395","mst")]
    expected={(c,g,k,r,"HOLD",p) for c,g in cases for k in ("REFERENCE","SEVERE") for r in (20,40,60) for p in ("SURPLUS_EXPORT","MATCHED_ZERO_EXPORT")}
    req(len(s)==60 and set(map(tuple,s[keys].to_numpy()))==expected,"D3 unique scope")
    records=[]
    for (c,g,k),grp in s.groupby(keys[:3]):
        with zipfile.ZipFile(folder/(c+"_"+g+"_"+k+".zip")) as z, zipfile.ZipFile(base/(c+".zip")) as src:
            m=json.loads(z.read("case_manifest.json"));sm=json.loads(src.read("case_manifest.json"))
            names={f"R{x.reserve_pct}_{x.mode}_{x.policy}.csv" for x in grp.itertuples(index=False)}
            req(len(names)==6 and set(m["member_sha256"])==names and set(z.namelist())==names|{"case_manifest.json"} and z.testzip() is None,"D3 member scope")
            req((m["cohort"],m["geometry"],m["condition"])==(c,g,k) and sm["cohort"]==c,"Archive identity")
            frames=[]
            for x in grp.itertuples(index=False):
                import hashlib
                tag=f"R{x.reserve_pct}_{x.mode}_{x.policy}.csv";sn=f"R{x.reserve_pct}_{x.policy}.csv"
                raw=z.read(tag);sr=src.read(sn)
                digest=hashlib.sha256(raw).hexdigest();sd=hashlib.sha256(sr).hexdigest()
                qq=q[(q.cohort==c)&(q.reserve_pct==x.reserve_pct)&(q.policy==x.policy)]
                req(digest==m["member_sha256"][tag] and len(qq)==1 and sd==sm["member_sha256"][sn]==qq.iloc[0].member_sha256,"Member source identity")
                f=pd.read_csv(io.BytesIO(raw),parse_dates=["timestamp_lst"]);e=pd.read_csv(io.BytesIO(sr),parse_dates=["timestamp_lst"])
                req(len(f)==len(e)==8760 and pd.DatetimeIndex(f.timestamp_lst).equals(CLOCK) and pd.DatetimeIndex(e.timestamp_lst).equals(CLOCK) and np.array_equal(f.hour_index,np.arange(8760)),"Clock")
                close(f.pv_dc_kw,e.pv_dc_available_kw,"PV");close(f.inverter_kw,e.inverter_ac_kw,"Inverter P")
                req(f.inverter_kw.between(0,(3 if c.endswith("113699") else 5)+1e-8).all() and f.status.eq("CONVERGED").all() and f.ok.isin([True,False]).all(),"AC rows")
                metrics=["min_v_pu","max_v_pu","lv_min_pu","lv_max_pu","max_trafo_pct","max_line_pct","loss_kw"]
                req(np.isfinite(f[metrics].to_numpy(float)).all() and (f.lv_min_pu<=f.lv_max_pu).all() and (f.min_v_pu<=f.max_v_pu).all(),"Finite retained metrics")
                # Legacy min_v_pu/max_v_pu can be household extrema, not proven all-bus.
                hard=(f.min_v_pu>=.95-1e-6)&(f.max_v_pu<=1.05+1e-6)&(f.lv_min_pu>=.95-1e-6)&(f.lv_max_pu<=1.05+1e-6)&(f.max_trafo_pct<=100+1e-4)&(f.max_line_pct<=100+1e-4)
                req(np.array_equal(f.ok.to_numpy(bool),hard.to_numpy(bool)),"Stored hard criteria parity")
                req(f.origin.isin(["NEW_AC","SIGNED_OR_MATCHED_REUSE"]).all(),"Origin")
                new=f.origin.eq("NEW_AC");hasp=f.pcc_signed_kw.notna();hasq=f.pcc_q_kvar.notna()
                req((hasp[new]&hasq[new]).all() and np.isfinite(f.loc[hasp,"pcc_signed_kw"]).all() and np.isfinite(f.loc[hasq,"pcc_q_kvar"]).all(),"PCC availability")
                resid=f.pcc_signed_kw-e.demand_kw+f.inverter_kw-f.loss_kw
                req((resid[hasp].abs()<.002).all(),"Stored PCC active balance")
                night=e.pv_dc_available_kw<=1e-9;bad=~hard
                vals=dict(hours=len(f),converged=int(f.status.eq("CONVERGED").sum()),failed=int(bad.sum()),day_failed=int((bad&~night).sum()),night_failed=int((bad&night).sum()),min_lv_v=f.lv_min_pu.min(),max_trafo_pct=f.max_trafo_pct.max(),max_line_pct=f.max_line_pct.max(),loss_kwh=f.loss_kw.sum(),new_AC=int(new.sum()),reuse=int((~new).sum()))
                for key,val in vals.items():req(abs(float(getattr(x,key))-float(val))<1e-7,"D3 summary "+key)
                records.append(dict(cohort=c,geometry=g,condition=k,reserve_pct=x.reserve_pct,mode=x.mode,policy=x.policy,member_sha256=digest,source_member_sha256=sd,**vals,pcc_p_present=int(hasp.sum()),pcc_q_present=int(hasq.sum()),all_bus_extrema_certified=False,status="PASS"))
                frames.append(f[["hour_index","inverter_kw","ok"]+metrics])
            f=pd.concat(frames,ignore_index=True)
            a=f.groupby(["hour_index","inverter_kw"],sort=False)[["ok"]+metrics]
            spread=a.max().astype(float)-a.min().astype(float)
            req((spread.abs().to_numpy()<=1e-7).all(),"Identical hourly injection stored metric parity")
    req(len(records)==60 and sum(x["hours"] for x in records)==525600 and sum(x["new_AC"] for x in records)==71073 and sum(x["reuse"] for x in records)==454527 and sum(x["failed"] for x in records)==856,"D3 audit scope")
    pd.DataFrame(records).to_csv(out/"cr05d3_readback.csv",index=False)
    return 525600
