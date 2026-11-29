"""B4.1: matched inverter placement at signed B4 sampled P, no LP or annual AC.
HEAD retained as baseline. MIDDLE and END are hypothetical topology-relative sites.
"""
from pathlib import Path
import argparse,base64,hashlib,io,json,zipfile
import numpy as np
import pandas as pd
import networkx as nx
from run_b4_exact_cohort_pilot import HERE,BASE,verify,tables,read_archive,make_territory,build_net,ac,check
from qualify_and_plot_b4 import load
def sha(b):return hashlib.sha256(b).hexdigest()
KEY=["run_id","case_id","condition","layout","transformer_kva","hour_index"]
DIMS=["run_id","case_id","condition","layout","transformer_kva"]
def net_for(territory,nodes,where):
    for row in nodes.itertuples():
        name="HOUSE_"+str(row.house_id) if pd.notna(row.house_id) and str(row.house_id) else "SUPPLY"
        territory.graph.nodes[name].update(x=float(row.longitude),y=float(row.latitude))
    net,meta=build_net(territory,where)
    # A midpoint split preserves the original route and each source branch's impedance and calibre.
    def lengths(g):
        d={}
        for _,_,e in g.edges(data=True):
            k=(e["source_fid"],e["material"],e["calibre"]);d[k]=d.get(k,0)+float(e["length_m"])
        return d
    a,b=lengths(territory.graph),lengths(meta["graph"])
    check(set(a)==set(b) and all(abs(a[k]-b[k])<1e-6 for k in a),"split branch invariant")
    check(nx.is_tree(meta["graph"]) and not meta["fallback_conductors"],"placement topology")
    return net,meta
def evaluate(net,meta,values,pf,p):
    r=ac(net,meta,values,pf,p)
    if r["converged"]:
        v=net.res_bus.loc[list(meta["buses"].values()),"vm_pu"]
        r.update(inverter_voltage_pu=float(net.res_bus.at[meta["inv_bus"],"vm_pu"]),min_lv_voltage_pu=float(v.min()),max_lv_voltage_pu=float(v.max()))
        r["all_lv_pass"]=bool(r["screen_pass"] and v.min()>=.95-1e-8 and v.max()<=1.05+1e-8)
    else:r["all_lv_pass"]=False
    return r
def clean(row):
    return {k:(None if pd.isna(v) else v.item() if isinstance(v,np.generic) else v) for k,v in row.items()}
def main():
    a=argparse.ArgumentParser();a.add_argument("--repo-root",type=Path,default=Path("."));a.add_argument("--b1",type=Path,required=True);a.add_argument("--out",type=Path,required=True);a.add_argument("--preflight-only",action="store_true");x=a.parse_args()
    root=x.repo_root.resolve();verify(root);read_archive()
    r1=json.loads((HERE/"B1_RUN_3124217129_RECEIPT.json").read_text(encoding="utf-8"));g=tables(x.b1,r1)
    receipt=json.loads((HERE/"B4_RUN_3127281806_RECEIPT.json").read_text(encoding="utf-8"));r=receipt["report"]
    d=load(HERE/"outputs/b4_2026-11-28/B4_COMPACT.zip",receipt["archive"]["sha256"],r)
    z=d["sampled_ac.csv"];plan=d["plan.csv"].set_index("run_id")
    check(len(z)==5432 and z.converged.all() and int(z.screen_pass.sum())==4223 and not z.duplicated(KEY).any() and z.inverter_q_kvar.eq(0).all(),"B4 baseline")
    raw=pd.read_csv(root/(BASE+"household_profiles_2025_excel_35.csv"));m=pd.read_csv(root/(BASE+"fixed_house_to_profile_map.csv"))
    profiles=pd.DataFrame({r.house:raw[r.profile_column] for r in m.itertuples()})
    check(profiles.shape==(8760,35) and np.allclose(profiles.sum(),1898,atol=1e-7,rtol=0),"profiles")
    rows=[];smokes=[];sites=[];seen=set();groups=z.groupby(DIMS,sort=True)
    check(len(groups)==252,"config count")
    for k,t in groups:
        run,cid,cond,layout,kva=k;pr=plan.loc[run];h=pr.members.split(";")
        stratum=(str(t.topology.iloc[0]),cond)
        if x.preflight_only and stratum in seen:continue
        seen.add(stratum)
        no=g["network_nodes"];no=no[no.case_id.eq(cid)];en=g["network_branches"];en=en[en.case_id.eq(cid)]
        pf=float(t.pf.iloc[0]);factor=float(t.route_factor.iloc[0]);check(t.pf.eq(pf).all() and t.route_factor.eq(factor).all(),"factor")
        terr,_,_=make_territory(no,en,factor,layout,float(kva))
        # Replay head at maximum recorded inverter P in every configuration.
        net,meta=net_for(terr,no,"head");check(set(meta["loads"])==set(h),"membership")
        sample=t.sort_values(["inverter_p_kw","hour_index"],ascending=[False,True]).iloc[0]
        i=int(sample.hour_index);ans=evaluate(net,meta,profiles.iloc[i],pf,float(sample.inverter_p_kw))
        check(ans["converged"] and ans["screen_pass"]==sample.screen_pass,"head parity")
        for col in ["min_voltage_pu","max_voltage_pu","trafo_loading_pct","line_loading_pct","pcc_p_kw","pcc_q_kvar","loss_kw","balance_residual_kw"]:
            check(abs(ans[col]-float(sample[col]))<1e-7,"head regression "+col)
        smokes.append(dict(zip(DIMS,k))|dict(hour_index=i,**ans))
        for place in ["middle","end"]:
            net,meta=net_for(terr,no,place);check(set(meta["loads"])==set(h),"placement membership")
            node=meta["node"];gmeta=meta["graph"];coord=gmeta.nodes[node]
            sites.append(dict(zip(DIMS,k))|dict(placement=place,node=node,longitude=coord["x"],latitude=coord["y"],root_distance_m=meta["dist"][node],hypothetical=True))
            for row in (pd.DataFrame([sample]) if x.preflight_only else t).itertuples():
                i=int(row.hour_index);vals=profiles.iloc[i]
                check(abs(float(vals[h].sum())-row.gross_kw)<1e-8 and pd.Timestamp(raw.timestamp.iloc[i])==pd.Timestamp(row.timestamp),"source time/load")
                check(-1e-8<=row.inverter_p_kw<=pr.inverter_kva+1e-6,"P bound")
                ans=evaluate(net,meta,vals,pf,row.inverter_p_kw)
                rows.append(dict(zip(DIMS,k))|dict(site_id=row.site_id,topology=row.topology,hour_index=i,timestamp=row.timestamp,placement=place,inverter_p_kw=row.inverter_p_kw,gross_kw=row.gross_kw,pf=pf,route_factor=factor,inverter_q_kvar=0.,head_pass=bool(row.screen_pass),**ans))
        if x.preflight_only and len(smokes)==4:break
    x.out.mkdir(parents=True,exist_ok=False)
    for name,data in [("head_regression",smokes),("placement_points",rows),("placement_locations",sites)]:pd.DataFrame(data).to_csv(x.out/(name+".csv"),index=False)
    if x.preflight_only:
        check(len(smokes)==4 and len(rows)==8,"preflight count")
        print("B41_PREFLIGHT_JSON "+json.dumps(dict(status="PASS",head_regressions=4,new_placement_solves=8,source_sha256=receipt["archive"]["sha256"]),allow_nan=False),flush=True);return
    p=pd.DataFrame(rows);check(len(smokes)==252 and len(p)==10864 and not p.duplicated(KEY+["placement"]).any(),"coverage")
    check(p.groupby(KEY).size().eq(2).all(),"matched placement")
    p["outcome"]=np.select([p.head_pass&p.screen_pass,~p.head_pass&p.screen_pass,p.head_pass&~p.screen_pass],["BOTH_PASS","RESCUED","LOST"],default="NEITHER")
    s=p.groupby(["placement","topology","condition","layout","transformer_kva"]).agg(points=("screen_pass","size"),converged=("converged","sum"),passed=("screen_pass","sum"),all_lv_pass=("all_lv_pass","sum")).reset_index()
    o=p.groupby(["placement","topology","condition","outcome"]).size().unstack(fill_value=0).reset_index()
    p.to_csv(x.out/"placement_points.csv",index=False);s.to_csv(x.out/"placement_summary.csv",index=False);o.to_csv(x.out/"paired_summary.csv",index=False)
    report=dict(status="COMPLETE_B41_SAMPLED_PLACEMENT",source_sha256=receipt["archive"]["sha256"],head_regression_solves=len(smokes),new_placement_solves=len(p),annual_AC_solves=0,LP_solves=0,summary=[clean(a) for a in s.to_dict("records")],paired=[clean(a) for a in o.to_dict("records")],output_hashes={f.name:sha(f.read_bytes()) for f in x.out.glob("*.csv")})
    (x.out/"manifest.json").write_text(json.dumps(report,indent=2,allow_nan=False)+"\n",encoding="utf-8");print("B41_REPORT_JSON "+json.dumps(report,separators=(",",":"),allow_nan=False),flush=True)
    with zipfile.ZipFile(x.out/"B41_COMPACT.zip","w",compression=zipfile.ZIP_DEFLATED) as zz:
        for f in list(x.out.glob("*.csv"))+[x.out/"manifest.json"]:zz.write(f,f.name)
    b=(x.out/"B41_COMPACT.zip").read_bytes();print("B41_ARCHIVE_JSON "+json.dumps(dict(size=len(b),sha256=sha(b))),flush=True)
    if len(b)<=2200000:
        s=base64.b64encode(b).decode();n=(len(s)+3999)//4000
        for i in range(n):print(f"B41_SOURCE_BYTES|{i}|{n}|"+s[i*4000:(i+1)*4000],flush=True)
    else:print("B41_ARCHIVE_TRACE_EXPORT_SKIPPED_SIZE",flush=True)
if __name__=="__main__":main()
