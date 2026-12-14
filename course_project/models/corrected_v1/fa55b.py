"""FA5.5b: bounded conditional full-load island and causal restoration witnesses.
No field GFM capability, load shedding policy, dynamic transfer, or probability claim.
"""
import io,json,math,os,sys
from pathlib import Path
import numpy as np
from scipy.sparse import lil_matrix, diags
from scipy.sparse.linalg import splu
from kernel import CFG,terminal_current,dc_step,solve
from grid_only import dump,reference_networks
from geometry import source_geometry
from geometry_severe import source_geometry as severe_geometry
from fa55a import inventory,resources,archive,BATCHES,git_bytes,sha,check
from fa54c import night,safe
from controller import step
from qualify_network_retry import compare
HERE=Path(__file__).resolve().parent
BASE="course_project/results/fa55a_pipeline_3196497196/"
D=24;R=72;N=8760;EI=CFG["eta_inverter"];ETA=CFG["eta_battery"]
POLICY="SURPLUS_EXPORT"
def predecessor():
    receipt=json.loads((HERE/"FA5_5A_RECEIPT.json").read_text())
    raw=git_bytes(BASE+"publication_manifest.json");check(sha(raw)==receipt["publication_sha256"],"outage publication hash")
    p=json.loads(raw);check(p["pipeline_id"]=="3196497196" and p["logical_battery_events"]==489272 and p["pv_only_events"]==174740 and p["independent_scalar_events"]==419376,"outage scope")
    sr=git_bytes(BASE+"summary.json");check(sha(sr)==p["summary_sha256"],"summary hash")
    return p,json.loads(sr)["rows"]
def event_source(batch,key,p):
    m0=next(x for x in p["batches"] if x["batch"]==batch)
    b=git_bytes(BASE+batch+"/manifest.json");check(sha(b)==m0["sha256"],"outage batch hash");m=json.loads(b)
    a=next(x for x in m["archives"] if x["case"]==key);r=next(x for x in p["archives"] if x["batch"]==batch and x["archive"]==a["archive"])
    raw=git_bytes(BASE+r["name"]);check(len(raw)==r["bytes"] and sha(raw)==a["sha256"]==r["sha256"],"event archive hash")
    with np.load(io.BytesIO(raw),allow_pickle=False) as z:
        e=z["p0_ens_kwh"].copy();end=z["p0_end_soc_kwh"].copy();clock=z["start_timestamp"].copy()
    check(len(e)==8737 and np.isfinite(e).all(),"outage event scope")
    # Only complete 24h + 72h non-wrapping witness windows; rank by existing energy-only ENS.
    ids=np.arange(N-D-R+1);rank=ids[np.lexsort((ids,e[ids]))];chosen=[int(rank[0]),int(rank[len(rank)//2]),int(rank[-1])]
    check(len(set(chosen))==3,"distinct witnesses")
    return [(label,j,float(e[j]),float(end[j]),str(clock[j])) for label,j in zip(("LOW_ENS","MEDIAN_ENS","HIGH_ENS"),chosen)],r["sha256"]
class Island:
    """Fixed ideal three-wire 120/-120/0 V secondary source; primary isolated."""
    def __init__(self,n):
        self.edges=n["edges"];self.kva=n["kva"]
        self.nodes={"sec":(0,1,2)}|{ch:tuple(ids) for _,ch,ids,_,_ in self.edges}
        self.ideal=np.array([120.,-120.,0.],complex)
        self.index={k:j for j,k in enumerate((node,i) for node,ids in self.nodes.items() for i in ids)}
        self.ix={node:[self.index[node,i] for i in ids] for node,ids in self.nodes.items()}
        Y=lil_matrix((len(self.index),len(self.index)),dtype=complex)
        for pa,ch,ids,z,cap in self.edges:
            y=np.linalg.inv(z)
            for i,a in enumerate(ids):
                for j,b in enumerate(ids):
                    u,v,w,t=self.index[pa,a],self.index[pa,b],self.index[ch,a],self.index[ch,b]
                    Y[u,v]+=y[i,j];Y[w,t]+=y[i,j];Y[u,t]-=y[i,j];Y[w,v]-=y[i,j]
        self.Y=Y.tocsc()
        # Solve increments from the exact zero-load profile. The short service stubs
        # create large admittances; solving absolute voltages subtracts large
        # nearly equal source terms and can hit a roundoff floor.
        self.Yll=self.Y[3:,3:].tocsc()
        self.scale=1/np.sqrt(np.abs(self.Yll.diagonal()))
        S=diags(self.scale,format="csc")
        self.factor=splu((S@self.Yll@S).tocsc())
        self.init=np.array([self.ideal[i] for node,i in self.index],complex)
        def solve_delta(rhs):
            x=self.scale*self.factor.solve(self.scale*rhs)
            # Residual correction on the same independent nodal linear system.
            for _ in range(2):
                res=rhs-self.Yll@x
                x+=self.scale*self.factor.solve(self.scale*res)
            return x
        self.solve_delta=solve_delta
        self.cache={}
    def point(self,j,loads):
        if j in self.cache:return self.cache[j]
        edges=self.edges;v={node:self.ideal.copy() for node in self.nodes}
        # Native radial sweep with ideal secondary root, no transformer loss/primary path.
        for it in range(500):
            curr={node:np.zeros(3,complex) for node in self.nodes}
            for node,a,b,s in loads:curr[node]+=terminal_current(v[node],a,b,s)
            br={}
            for pa,ch,ids,z,cap in reversed(edges):
                br[ch]=curr[ch].copy();curr[pa]+=curr[ch]
            nxt={"sec":self.ideal.copy()}
            for pa,ch,ids,z,cap in edges:
                ix=list(ids);nxt[ch]=nxt[pa].copy();nxt[ch][ix]-=z@br[ch][ix]
            err=max(float(np.max(abs(nxt[node][list(ids)]-v[node][list(ids)]))) for node,ids in self.nodes.items());v=nxt
            if err<1e-10:break
        else:raise RuntimeError("island radial nonconvergence")
        # Independent nodal-admittance fixed point, not the radial recursion.
        u=self.init.copy();delta=np.zeros(len(u)-3,complex)
        for jt in range(500):
            inj=np.zeros(len(u),complex)
            for node,a,b,s in loads:
                ia,ib=self.index[node,a],self.index[node,b]
                i=0j if s==0 else np.conj(s/(u[ia]-u[ib]));inj[ia]+=i;inj[ib]-=i
            nxt_delta=self.solve_delta(-inj[3:])
            e=float(np.max(abs(nxt_delta-delta)));delta=nxt_delta
            u=self.init+np.r_[np.zeros(3,complex),delta]
            if e<1e-9:break
        else:raise RuntimeError(f"island nodal increment nonconvergence hour={j} increment={e:.6e}")
        # Independently reconstruct branch currents from voltage drops in the
        # increment coordinate, then evaluate physical KCL at each conductor.
        du=np.r_[np.zeros(3,complex),delta]
        nb={node:np.zeros(3,complex) for node in self.nodes}
        for node,ia,ib,s in loads:
            nb[node]+=terminal_current(np.array([u[self.index[node,i]] if (node,i) in self.index else self.ideal[i] for i in range(3)]),ia,ib,s)
        nodalroot=nb["sec"].copy()
        branch_error=0.
        for pa,ch,ids,z,cap in edges:
            ix=list(ids)
            ni=np.linalg.solve(z,du[self.ix[pa]][[self.nodes[pa].index(i) for i in ids]]-du[self.ix[ch]])
            nb[pa][ix]+=ni;nb[ch][ix]-=ni
            if pa=="sec":nodalroot[ix]+=ni
            branch_error=max(branch_error,float(np.max(abs(ni-br[ch][ix]))))
        kcl=max(float(np.max(abs(nb[node]))) for node in self.nodes if node!="sec")
        check(kcl<1e-5 and branch_error<1e-5,f"independent nodal branch KCL {kcl:.6e}, error {branch_error:.6e}")
        vd=float(max(abs(u[idx]-v[node][i]) for (node,i),idx in self.index.items()))
        check(vd<1e-5,"independent island voltage")
        root=curr["sec"];check(abs(root.sum())<1e-8,"island KCL")
        idiff=float(np.max(abs(nodalroot-root)));check(idiff<1e-5,"independent island root current")
        loss=sum(np.vdot(br[ch][list(ids)],z@br[ch][list(ids)]) for pa,ch,ids,z,cap in edges)
        va=np.dot(self.ideal,np.conj(root));delivered=sum(s for _,_,_,s in loads)
        bal=float(abs(va-delivered-loss));check(bal<1e-5,"island complex power balance")
        ln=[float(abs(v[node][i]-v[node][2])) for node,ids in self.nodes.items() for i in ids if i!=2]
        ll=[float(abs(v[node][0]-v[node][1])) for node,ids in self.nodes.items() if len(ids)==3]
        flags=[]
        if min(ln)<114 or max(ln)>126 or min(ll)<228 or max(ll)>252:flags.append("VOLTAGE")
        if abs(va)>self.kva*1000+1e-8:flags.append("SOURCE_KVA")
        # Conditional symmetric leg/neutral current bound; actual GFM neutral rating unknown.
        limit=min(20.8,self.kva*1000/240)
        if max(abs(root[:2]))>limit+1e-8:flags.append("SOURCE_LEG")
        if abs(root[2])>limit+1e-8:flags.append("SOURCE_NEUTRAL")
        if any(max(abs(br[ch][list(ids)]))>cap+1e-8 for pa,ch,ids,z,cap in edges):flags.append("CONDUCTOR")
        out=dict(p_kw=float(va.real/1000),q_kvar=float(va.imag/1000),loss_kw=float(loss.real/1000),min_ln_v=min(ln),max_ln_v=max(ln),min_ll_v=min(ll),max_ll_v=max(ll),max_leg_a=float(max(abs(root[:2]))),neutral_a=float(abs(root[2])),flags=flags,voltage_error_v=vd,current_error_a=idiff,complex_balance_va=bal,nodal_kcl_a=kcl,nodal_branch_error_a=branch_error,nodal_iterations=jt+1,nodal_increment_v=e)
        self.cache[j]=out;return out
def load_at(n,a,j,pf):
    check(list(a["houses"])==sorted(n["house_terminals"]),"house order")
    return [(n["house_terminals"][h][0],n["house_terminals"][h][1],2,complex(w*1000,w*1000*math.tan(math.acos(pf)))) for h,w in zip(a["houses"],a["demand_kw"][j])]
def outage_trace(n,a,j,mods,pf,model):
    soc=float(a["soc_before_kwh"][j]);cap=mods*5.12;floor=.2*cap;port=min(mods*2.24,5.376,3 if n["kva"]==3 else float("inf"))
    rows=[];live=True
    for h in range(D):
        k=j+h;pv=float(a["pv_dc_kw"][k]);demand=float(a["demand_kw"][k].sum());before=soc
        point=model.point(k,load_at(n,a,k,pf));why=list(point["flags"])
        need=max(0.,point["p_kw"]/EI-pv);avail=min(port,max(0.,(soc-floor)*ETA))
        if need>avail+1e-10:why.append("ENERGY_PORT")
        if not live:why.append("LATCHED_OFF")
        on=not why
        if on:
            ac=point["p_kw"];dis=need;c=min(port,max(0.,(cap-soc)/ETA),max(0.,pv-ac/EI))
            spill=max(0.,pv+dis-c-ac/EI);served=demand
        else:
            live=False;ac=dis=c=served=0.;spill=pv
        soc=float(dc_step(n["kva"],mods,soc,pv,c,dis,ac,spill))
        rows.append(dict(hour=k,offset=h,timestamp=str(a["timestamp"][k]),demand=demand,pv=pv,before=before,after=soc,charge=c,discharge=dis,ac=ac,spill=spill,served=served,ens=demand-served,on=on,reasons=why,point=point))
    return rows
def recovery_trace(n,a,j,mods,reserve,mode,pf,soc):
    rows=[];witness=None
    for h in range(R):
        k=j+D+h;pv=float(a["pv_dc_kw"][k]);before=soc;normal_before=float(a["soc_before_kwh"][k]);normal_after=float(a["soc_after_kwh"][k])
        loads=load_at(n,a,k,pf);reused=(soc==normal_before)
        if reused:
            ac=float(a["ac_kw"][k]);c=float(a["charge_dc_kw"][k]);d=float(a["discharge_dc_kw"][k]);spill=float(a["curtail_dc_kw"][k])
            soc=normal_after;pc=float(a["primary_complex_va"][k].real/1000);loss=float(a["loss_w"][k].sum()/1000);adverse=bool(a["flags"][k].any())
        else:
            if mode=="RELEASE" and pv<=1e-9:
                cache={}
                def trial(ac):
                    if ac not in cache:cache[ac]=solve(n["kva"],n["edges"],loads+[("sec",0,1,-complex(ac*1000,0))],1.,0)
                    return cache[ac]
                pair,reason=night(n["kva"],n["edges"],loads,pv,soc,mods,reserve,trial(0.)["primary_va"].real/1000,trial)
                ac,spill,c,d,soc=pair[0];o=trial(ac)
            else:
                x=step(n["kva"],n["edges"],loads,mods,soc,pv,reserve,POLICY)
                ac,c,d,spill,soc=[x[z] for z in ("ac_kw","charge_dc_kw","discharge_dc_kw","curtail_dc_kw","soc_after_kwh")]
                o=solve(n["kva"],n["edges"],loads+[("sec",0,1,-complex(ac*1000,0))],1.,0)
            pc=float(o["primary_va"].real/1000);loss=float((o["line_w"]+o["coil_w"]+o["excitation_w"])/1000);adverse=not safe(o,n["edges"])
            if witness is None:witness=dict(hour=k,**compare(n["kva"],n["edges"],loads,ac,1.,0))
        demand=float(a["demand_kw"][k].sum());check(abs(pc+ac-demand-loss)<1e-8,"rejoin AC balance")
        check(abs(dc_step(n["kva"],mods,before,pv,c,d,ac,spill)-soc)<1e-8,"rejoin DC balance")
        check((c<=1e-10 or pc<=1e-8) and (d<=1e-10 or pc>=-1e-8),"rejoin policy")
        rows.append(dict(hour=k,offset=h,timestamp=str(a["timestamp"][k]),demand=demand,pv=pv,before=before,after=float(soc),charge=float(c),discharge=float(d),spill=float(spill),ac=float(ac),pcc=pc,loss=loss,normal_before=normal_before,normal_after=normal_after,normal_pcc=float(a["primary_complex_va"][k].real/1000),normal_adverse=bool(a["flags"][k].any()),adverse=adverse,reused=reused))
    return rows,witness
def summarize(o,r,s,label,j,oldens,oldend,clock,source):
    cap=s["modules"]*5.12;reserve=cap*s["reserve"]
    first=lambda initial,values:0 if initial else next((i+1 for i,v in enumerate(values) if v),None)
    return dict(case=s["case"],condition=s["condition"],modules=s["modules"],reserve=s["reserve"],mode=s["mode"],selection=label,start_hour=j,start_timestamp=clock,source_sha256=source,
        energy_only_ens_kwh=oldens,energy_only_end_soc_kwh=oldend,conditional_ens_kwh=sum(x["ens"] for x in o),full_load_prefix_hours=sum(x["on"] for x in o),start_soc_kwh=o[0]["before"],island_end_soc_kwh=o[-1]["after"],
        first_shutdown_reasons=next((x["reasons"] for x in o if not x["on"]),[]),initial_soc_gap_kwh=max(0.,r[0]["normal_before"]-r[0]["before"]),
        first_at_or_above_normal_soc_hours=first(r[0]["before"]>=r[0]["normal_before"]-1e-8,[x["after"]>=x["normal_after"]-1e-8 for x in r]),
        first_at_or_above_reserve_hours=first(r[0]["before"]>=reserve-1e-8,[x["after"]>=reserve-1e-8 for x in r]),
        end_soc_gap_kwh=max(0.,r[-1]["normal_after"]-r[-1]["after"]),recovery_import_kwh=sum(max(0.,x["pcc"]) for x in r),normal_import_kwh=sum(max(0.,x["normal_pcc"]) for x in r),
        recovery_exceedance_hours=sum(x["adverse"] for x in r),normal_exceedance_hours=sum(x["normal_adverse"] for x in r),exact_reuse_hours=sum(x["reused"] for x in r))
def validate_event(e,s,kva,mods):
    o=e["island"];r=e["recovery"];check(len(o)==D and len(r)==R,"trace duration")
    seq=o+r;cap=mods*5.12;check(all(abs(x["after"]-y["before"])<1e-8 for x,y in zip(seq,seq[1:])),"trace continuity")
    check(all(y["hour"]==x["hour"]+1 for x,y in zip(seq,seq[1:])),"trace clock")
    for x in seq:
        after=dc_step(kva,mods,x["before"],x["pv"],x["charge"],x["discharge"],x["ac"],x["spill"])
        check(abs(after-x["after"])<1e-8,"stored DC")
    for x in o:
        pt=x["point"];check(pt["voltage_error_v"]<1e-5 and pt["current_error_a"]<1e-5 and pt["complex_balance_va"]<1e-5 and pt["nodal_kcl_a"]<1e-5 and pt["nodal_branch_error_a"]<1e-5 and pt["nodal_increment_v"]<1e-9,"island independent audit")
        check(abs(x["served"]+x["ens"]-x["demand"])<1e-8,"ENS")
        if x["on"]:
            check(not x["reasons"] and not pt["flags"] and abs(x["ac"]-x["served"]-pt["loss_kw"])<1e-8,"full-load supply")
        else:check(x["served"]==x["ac"]==x["charge"]==x["discharge"]==0 and bool(x["reasons"]),"latched off")
    check(not any(not x["on"] and y["on"] for x,y in zip(o,o[1:])),"no restart")
    for x in r:
        check(abs(x["pcc"]+x["ac"]-x["demand"]-x["loss"])<1e-8,"stored rejoin balance")
        check((x["charge"]<=1e-10 or x["pcc"]<=1e-8) and (x["discharge"]<=1e-10 or x["pcc"]>=-1e-8),"stored rejoin policy")
    expected=summarize(o,r,s,e["summary"]["selection"],o[0]["hour"],e["summary"]["energy_only_ens_kwh"],e["summary"]["energy_only_end_soc_kwh"],o[0]["timestamp"],e["summary"]["source_sha256"])
    check(expected==e["summary"],"summary parity")
def run(batch,out):
    cond,design=inventory(batch);p,_=predecessor();pf=.98 if cond=="REFERENCE" else .95
    report,networks,profiles=(source_geometry if cond=="REFERENCE" else severe_geometry)(include_networks=True)
    ref=reference_networks(networks);out=Path(out);out.mkdir(parents=True,exist_ok=False)
    entries=[]
    for key,(kva,mods,pair) in design.items():
        path,s,rec=pair[0];check(s["case"].endswith(POLICY),"selected policy")
        a=archive(path,s,{s["archive"]:rec});n=ref[tuple(key.split("|"))]
        check(n["kva"]==kva,"geometry rating");model=Island(n)
        selected,source=event_source(batch,key,p);events=[]
        for label,j,oldens,oldend,clock in selected:
            check(str(a["timestamp"][j])==clock,"outage clock")
            try:
                o=outage_trace(n,a,j,mods,pf,model);r,w=recovery_trace(n,a,j,mods,s["reserve"],s["mode"],pf,o[-1]["after"])
            except Exception as exc:
                dump(out/"failure.json",dict(batch=batch,case=key,selection=label,start_hour=j,start_timestamp=clock,error=str(exc)))
                raise
            ss=summarize(o,r,s,label,j,oldens,oldend,clock,source)
            e=dict(summary=ss,island=o,recovery=r,dss_witness=w);validate_event(e,s,kva,mods);events.append(e)
            print("FA55B_EVENT_JSON "+json.dumps(ss,allow_nan=False),flush=True)
        name=key.replace("|","_")+".json";dump(out/name,dict(case=key,condition=cond,kva=kva,modules=mods,annual_source_sha256=s["sha256"],events=events))
        entries.append(dict(case=key,name=name,sha256=sha((out/name).read_bytes()),island_unique_points=len(model.cache),events=3))
    check(len(entries)==len(design),"batch coverage")
    dump(out/"manifest.json",dict(stage="FA5.5b conditional island and recovery",batch=batch,condition=cond,commit=os.environ["CI_COMMIT_SHA"],entries=entries,events=3*len(entries),island_hours=72*len(entries),recovery_hours=216*len(entries),new_annual_AC=0,new_LP=0))
if __name__=="__main__":run(sys.argv[1],sys.argv[2])
