"""C1b.8: minimal chronological correction and exact AC evidence reuse.
No new AC or LP; no global dispatch optimality claim. Fail closed if exact reuse
or chronological closure is not possible under the frozen hardware.
"""
import io, json, math, os, zipfile
import numpy as np
import pandas as pd
from case1.workflows.c1b_annual_selected_v1 import c, ROOT, METRICS, blob
from case1.workflows.c1b_night_p_v1 import PARENT, PARENT_SHA, TIMES

NIGHT=c.BASE+"outputs/c1b_night_p_2026-12-06/pipeline_3160529907/"
NIGHT_SHA="d918f73b0973dc086b31866c034cd54b00a495a50dad07e03a6df05fb4bf956d"
ETA_INV=.95
ETA_BAT=math.sqrt(.95)
BAT=8.610383666211986
FLOOR=5*((17.3/4)-.8*5.12)
CAP=5*17.3/4
TOL=1e-5

def signed(path,sha,mode,count):
    b=blob(path+"publication_manifest.json")
    c.require(c.sha(b)==sha,"Manifest SHA")
    m=json.loads(b)
    c.require(m["mode"]==mode and len(m["files"])==count,"Manifest identity")
    files={}
    for rel,item in m["files"].items():
        c.require(rel.startswith(path),"Source path scope")
        b=blob(rel)
        c.require(c.sha(b)==item["sha256"] and len(b)==item["bytes"],"Signed file "+rel)
        files[rel[len(path):]]=b
    return files

def frame(b,clock="timestamp"):
    return pd.read_csv(io.BytesIO(b),parse_dates=[clock],float_precision="round_trip").set_index(clock)

def closure(e):
    p=e.inverter_ac_kw;ch=e.battery_charge_dc_kw;dis=e.battery_discharge_dc_kw
    soc=e.battery_soc_usable_kwh;gen=e.pv_dc_generated_kw
    c.require(np.isfinite(e.select_dtypes(include="number").to_numpy()).all(),"Finite energy")
    c.require(e.index.equals(pd.date_range("2025-01-01",periods=8760,freq="h")),"Clock")
    c.require(ch.min()>=-TOL and dis.min()>=-TOL and ch.max()<=BAT+TOL and dis.max()<=BAT*ETA_BAT+TOL,"Battery power")
    c.require(not ((ch>1e-6)&(dis>1e-6)).any() and (ch<=gen+1e-6).all(),"No simultaneous operation or grid charge")
    c.require(soc.min()>=FLOOR-TOL and soc.max()<=CAP+TOL,"Physical SOC")
    c.require(p.min()>=-TOL and p.max()<=8+TOL and gen.min()>=-TOL and (gen<=e.pv_dc_available_kw+TOL).all(),"Generation/inverter")
    c.require(e.grid_import_kw.min()>=-TOL and e.grid_export_kw.abs().max()<=1e-6 and e.unserved_kw.abs().max()<=1e-6,"Grid/ENS")
    c.require(e.pcc_kva_proxy.max()<=5+1e-3,"Energy transformer proxy")
    r=dict(ac=float((p+e.grid_import_kw+e.unserved_kw-e.grid_export_kw-e.demand_kw).abs().max()),dc=float((gen+dis-ch-p/ETA_INV).abs().max()),soc=float(np.max(np.abs(soc.to_numpy()-np.roll(soc.to_numpy(),1)-ETA_BAT*ch.to_numpy()+dis.to_numpy()/ETA_BAT))),curtail=float((e.curtailed_pv_dc_kw-(e.pv_dc_available_kw-gen).clip(lower=0)).abs().max()))
    c.require(max(r.values())<=TOL,"Energy closure "+str(r))
    return r

def main():
    c.require(os.environ.get("CI_PROJECT_ID")=="88036556" and os.environ.get("CI_COMMIT_REF_PROTECTED")=="true","Protected runner")
    out=ROOT/"remote-research/c1b-chronology";out.mkdir(parents=True,exist_ok=False)
    af=signed(PARENT,PARENT_SHA,"c1b-annual",14)
    nf=signed(NIGHT,NIGHT_SHA,"c1b-night-p",4)
    nr=json.loads(nf["receipt.json"])
    c.require(nr["new_AC"]==nr["converged"]==58 and nr["new_LP"]==0 and nr["parent_manifest_sha256"]==PARENT_SHA,"Diagnostic receipt")
    c.require(set(nr["output_sha256"])==set(nf)-{"receipt.json"},"Diagnostic membership")
    for n,d in nr["output_sha256"].items():c.require(c.sha(nf[n])==d,"Diagnostic signature")
    label="PF98_L10"
    ar=json.loads(af[label+"/receipt.json"])
    for n,d in ar["output_sha256"].items():c.require(c.sha(af[label+"/"+n])==d,"Annual signature")
    annual=frame(af[label+"/FIXED_PQ_R16_8760.csv"])
    probes=frame(nf["probes.csv"]);targets=frame(nf["summary.csv"])
    c.require(tuple(map(str,targets.index))==TIMES and tuple(map(str,annual.index[~annual.full_lv_feasible]))==TIMES and len(probes)==58,"Failure scope")
    raw=c.verify(c.DEST)
    with zipfile.ZipFile(io.BytesIO(raw)) as z:
        e0=frame(z.read("remote-research/"+c.CASE+"_HEAD_RESERVE_8760.csv"),"timestamp_lst")
        report=json.loads(z.read("remote-research/A1_HEAD_RESERVE_ANNUAL_REPORT.json"))
    hw=next(x for x in report["energy_results"] if x["case"]==c.CASE)
    c.require(hw["pv_panels"]==27 and hw["battery_modules"]==5 and abs(hw["battery_power_dc_kw"]-BAT)<1e-9 and hw["inverter_kva"]==8 and hw["transformer_kva_assumed_or_evidenced"]==5,"Hardware identity")
    old_res=closure(e0)
    c.require(e0.index.equals(annual.index) and annual.status.eq("CONVERGED").all(),"Annual status")
    for x,y in (("inverter_ac_kw","scheduled_p_kw"),("demand_kw","demand_kw"),("pv_dc_available_kw","pv_available_kw")):c.require(np.max(np.abs(e0[x]-annual[y]))<=1e-7,"Annual input "+x)
    e=e0.copy();offset=0.;ledger=[];witnesses={};offsets=[]
    for t in e.index:
        if t in targets.index:
            old=float(e0.at[t,"inverter_ac_kw"]);new=float(targets.at[t,"selected_p_kw"])
            w=probes.loc[[t]]
            w=w[w.p_kw.eq(new)&w.exact_voltage_feasible]
            c.require(len(w)==1 and w.iloc[0].status=="CONVERGED" and float(w.iloc[0].q_kvar)==0,"Exact witness")
            w=w.iloc[0];witnesses[t]=w
            c.require(e0.at[t,"pv_dc_available_kw"]==0 and annual.at[t,"archived_q_kvar"]==0 and abs(old-targets.at[t,"original_p_kw"])<1e-9 and 0<=new<old,"Night target")
            c.require(abs(w.demand_kw-e0.at[t,"demand_kw"])<1e-7 and abs(w.actual_p_kw-new)<1e-9,"Witness P/load")
            c.require(c.qualified(w.all_lv_min_pu,w.all_lv_max_pu,w.max_trafo_pct,w.max_line_pct,w.pcc_p_kw) and w.all_lv_min_pu>=.95 and w.all_lv_max_pu<=1.05,"Witness feasibility")
            reduction=(old-new)/ETA_INV
            c.require(e.at[t,"battery_discharge_dc_kw"]>=reduction,"Available discharge")
            e.at[t,"inverter_ac_kw"]=new
            e.at[t,"battery_discharge_dc_kw"]-=reduction
            e.at[t,"grid_import_kw"]+=old-new
            offset+=reduction/ETA_BAT
            ledger.append(dict(timestamp=str(t),kind="NIGHT_DISCHARGE_REDUCTION",delta_ac_kw=new-old,delta_charge_dc_kw=0.,delta_discharge_dc_kw=-reduction,delta_pv_gen_dc_kw=0.,soc_offset_kwh=offset))
        elif offset>0 and e0.at[t,"battery_charge_dc_kw"]>0:
            # Sacrifice only subsequent PV charge; keep AC P/Q unchanged.
            cut=min(float(e0.at[t,"battery_charge_dc_kw"]),offset/ETA_BAT)
            e.at[t,"battery_charge_dc_kw"]-=cut
            e.at[t,"pv_dc_generated_kw"]-=cut
            e.at[t,"curtailed_pv_dc_kw"]=max(0.,e.at[t,"pv_dc_available_kw"]-e.at[t,"pv_dc_generated_kw"])
            offset=max(0.,offset-cut*ETA_BAT)
            if offset<1e-12:offset=0.
            ledger.append(dict(timestamp=str(t),kind="SUBSEQUENT_PV_CHARGE_REDUCTION",delta_ac_kw=0.,delta_charge_dc_kw=-cut,delta_discharge_dc_kw=0.,delta_pv_gen_dc_kw=-cut,soc_offset_kwh=offset))
        e.at[t,"battery_soc_usable_kwh"]+=offset
        offsets.append(offset)
    c.require(offset==0. and len(witnesses)==2,"Exact terminal SOC closure")
    e["pcc_p_kw"]=e.grid_import_kw-e.grid_export_kw
    e["pcc_kva_proxy"]=np.hypot(e.pcc_p_kw,e.pcc_q_kvar_proxy)
    new_res=closure(e)
    c.require(set(e.index[e.inverter_ac_kw!=e0.inverter_ac_kw])==set(targets.index),"Exact changed P scope")
    c.require(e.battery_soc_usable_kwh.iloc[-1]==e0.battery_soc_usable_kwh.iloc[-1],"Terminal SOC parity")
    # Keep common exact fields. Detailed loss partitions absent from witnesses
    # are not fabricated; all original annual evidence remains immutable.
    cols=["demand_kw","scheduled_p_kw","archived_q_kvar","pv_available_kw",*METRICS,"status","full_lv_feasible","house_feasible"]
    ac=annual[cols].copy()
    ac["evidence_kind"]="SIGNED_C1B6_ANNUAL"
    for t,w in witnesses.items():
        ac.at[t,"scheduled_p_kw"]=float(targets.at[t,"selected_p_kw"])
        for k in (*METRICS,"status","full_lv_feasible","house_feasible"):ac.at[t,k]=w[k]
        ac.at[t,"evidence_kind"]="SIGNED_C1B7_WITNESS"
    c.require(np.array_equal(ac.scheduled_p_kw.to_numpy(),e.inverter_ac_kw.to_numpy()) or np.max(np.abs(ac.scheduled_p_kw-e.inverter_ac_kw))<1e-9,"Exact AC command parity")
    c.require(ac.archived_q_kvar.equals(annual.archived_q_kvar) and ac.demand_kw.equals(annual.demand_kw) and ac.pv_available_kw.equals(annual.pv_available_kw),"Frozen Q/load/PV")
    ok=[c.qualified(row.all_lv_min_pu,row.all_lv_max_pu,row.max_trafo_pct,row.max_line_pct,row.pcc_p_kw) for row in ac.itertuples()]
    c.require(np.array_equal(ok,ac.full_lv_feasible.to_numpy()) and all(ok),"Annual AC evidence parity")
    c.require(ac.status.eq("CONVERGED").all(),"Converged evidence")
    c.require(np.max(np.abs(ac.pcc_p_kw-(ac.demand_kw-ac.scheduled_p_kw+ac.loss_kw)))<1e-4,"Physical balance")
    # Serialize exact float round-trip; no annual re-solving.
    e.to_csv(out/"energy_8760.csv")
    ac.to_csv(out/"ac_8760.csv")
    pd.DataFrame(ledger).to_csv(out/"change_ledger.csv",index=False)
    er=frame((out/"energy_8760.csv").read_bytes(),"timestamp_lst")
    acr=frame((out/"ac_8760.csv").read_bytes())
    c.require(closure(er)==new_res or max(closure(er).values())<=TOL,"Serialized energy closure")
    c.require(acr.index.equals(ac.index) and np.array_equal(acr.scheduled_p_kw.to_numpy(),ac.scheduled_p_kw.to_numpy()),"Serialized AC parity")
    def kpi(x,y):
        return dict(energy_import_kwh=float(x.grid_import_kw.sum()),pcc_import_kwh=float(y.pcc_p_kw.clip(lower=0).sum()),loss_kwh=float(y.loss_kw.sum()),curtail_dc_kwh=float(x.curtailed_pv_dc_kw.sum()),charge_dc_kwh=float(x.battery_charge_dc_kw.sum()),discharge_dc_kwh=float(x.battery_discharge_dc_kw.sum()),soc_min_kwh=float(x.battery_soc_usable_kwh.min()),soc_max_kwh=float(x.battery_soc_usable_kwh.max()),soc_terminal_kwh=float(x.battery_soc_usable_kwh.iloc[-1]),energy_ss_pct=float(100*(1-x.grid_import_kw.sum()/x.demand_kw.sum())),min_lv=float(y.all_lv_min_pu.min()),max_lv=float(y.all_lv_max_pu.max()),max_trafo_pct=float(y.max_trafo_pct.max()),max_line_pct=float(y.max_line_pct.max()),min_pcc_kw=float(y.pcc_p_kw.min()),pass_hours=int(y.full_lv_feasible.sum()))
    sm=dict(status="C1B8_CHRONOLOGY_COMPLETE",method="MINIMAL_CHANGE_PV_CHARGE_RECONCILIATION",old=kpi(e0,annual),corrected=kpi(e,ac),old_residual=old_res,corrected_residual=new_res,soc_offset_max_kwh=max(offsets),soc_changed_hours=sum(x>0 for x in offsets),ledger_rows=len(ledger),changed_p_hours=2,reused_annual=8758,reused_witness=2,new_AC=0,new_LP=0,annual_hours=8760,parent_manifest_sha256=PARENT_SHA,diagnostic_manifest_sha256=NIGHT_SHA,source_archive_sha256=c.sha(raw))
    (out/"summary.json").write_text(json.dumps(sm,indent=2,allow_nan=False),encoding="utf-8")
    rec=dict(status=sm["status"],annual_hours=8760,reused_annual=8758,reused_witness=2,new_AC=0,new_LP=0,parent_manifest_sha256=PARENT_SHA,diagnostic_manifest_sha256=NIGHT_SHA,output_sha256={f.name:c.sha(f.read_bytes()) for f in sorted(out.iterdir())})
    (out/"receipt.json").write_text(json.dumps(rec,indent=2,allow_nan=False),encoding="utf-8")
    print("C1B8_RESULT "+json.dumps(sm,allow_nan=False),flush=True)

if __name__=="__main__":
    main()
