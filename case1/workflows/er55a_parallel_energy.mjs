// Reproduce conditional bank energy screening using exact checked-in inputs; Node.js.
import fs from 'node:fs';
import path from 'node:path';
function shaAscii(s){
 const K=[0x428a2f98,0x71374491,0xb5c0fbcf,0xe9b5dba5,0x3956c25b,0x59f111f1,0x923f82a4,0xab1c5ed5,0xd807aa98,0x12835b01,0x243185be,0x550c7dc3,0x72be5d74,0x80deb1fe,0x9bdc06a7,0xc19bf174,0xe49b69c1,0xefbe4786,0x0fc19dc6,0x240ca1cc,0x2de92c6f,0x4a7484aa,0x5cb0a9dc,0x76f988da,0x983e5152,0xa831c66d,0xb00327c8,0xbf597fc7,0xc6e00bf3,0xd5a79147,0x06ca6351,0x14292967,0x27b70a85,0x2e1b2138,0x4d2c6dfc,0x53380d13,0x650a7354,0x766a0abb,0x81c2c92e,0x92722c85,0xa2bfe8a1,0xa81a664b,0xc24b8b70,0xc76c51a3,0xd192e819,0xd6990624,0xf40e3585,0x106aa070,0x19a4c116,0x1e376c08,0x2748774c,0x34b0bcb5,0x391c0cb3,0x4ed8aa4a,0x5b9cca4f,0x682e6ff3,0x748f82ee,0x78a5636f,0x84c87814,0x8cc70208,0x90befffa,0xa4506ceb,0xbef9a3f7,0xc67178f2];
 const h=new Int32Array([0x6a09e667,0xbb67ae85,0x3c6ef372,0xa54ff53a,0x510e527f,0x9b05688c,0x1f83d9ab,0x5be0cd19]),w=new Int32Array(64),n=s.length,len=Math.ceil((n+9)/64)*64;
 const data=new Uint8Array(len);for(let i=0;i<n;i++){let c=s.charCodeAt(i);if(c>127)throw Error("non-ASCII input");data[i]=c}data[n]=128;let view=new DataView(data.buffer);view.setUint32(len-8,Math.floor(n*8/4294967296));view.setUint32(len-4,n*8>>>0);
 const rot=(x,r)=>(x>>>r)|(x<<(32-r));
 for(let b=0;b<len;b+=64){for(let j=0;j<16;j++)w[j]=view.getInt32(b+j*4);for(let j=16;j<64;j++){let x=w[j-15],y=w[j-2];w[j]=(w[j-16]+(rot(x,7)^rot(x,18)^(x>>>3))+w[j-7]+(rot(y,17)^rot(y,19)^(y>>>10)))|0}let [a,b0,c,d,e,f,g,h0]=h;for(let j=0;j<64;j++){let t1=(h0+(rot(e,6)^rot(e,11)^rot(e,25))+((e&f)^(~e&g))+K[j]+w[j])|0,t2=((rot(a,2)^rot(a,13)^rot(a,22))+((a&b0)^(a&c)^(b0&c)))|0;h0=g;g=f;f=e;e=(d+t1)|0;d=c;c=b0;b0=a;a=(t1+t2)|0}let v=[a,b0,c,d,e,f,g,h0];for(let j=0;j<8;j++)h[j]=(h[j]+v[j])|0}
 return Array.from(h,x=>(x>>>0).toString(16).padStart(8,"0")).join("");
}
function runStudy(profile,pv,mapping){
 const check=(c,m)=>{if(!c)throw Error(m)},near=(a,b,t=1e-8)=>check(Math.abs(a-b)<=t,`mismatch ${a} ${b}`);
 const pins={profile:"74a66b2795769e564a41e859fab665fc3db65ae81dfdfc53e1addf6aa459dd8c",pv:"042f1827fa1c9287d02d376098f18b11cec3c60a432768d21285f0016de59c15",mapping:"81b736a29a1b2b3921663b58a267d8217d45e630881d215a182df7454e3471f9"};
 check(shaAscii(profile)===pins.profile&&shaAscii(pv)===pins.pv&&shaAscii(mapping)===pins.mapping,"signed input hashes");
 const [ph,...pr]=profile.trimEnd().split(/\r?\n/),cols=ph.split(","),map=Object.fromEntries(mapping.trimEnd().split(/\r?\n/).slice(1).map(l=>{let q=l.split(",");return[q[0],cols.indexOf(q[2])]}));
 const groups=[["H02","H03","H04","H24","H25","H26"],["H01","H27","H28","H29","H34","H35"]];
 check(new Set(groups.flat()).size===12&&groups.flat().every(h=>map[h]>0),"frozen groups");
 const clock=[],d0=[],d1=[],sums=new Array(35).fill(0);
 for(const l of pr){let q=l.split(",");check(q.length===36,"profile row");clock.push(q[0]);let v=q.slice(1).map(Number);check(v.every(x=>Number.isFinite(x)&&x>=0),"nonnegative demand");v.forEach((x,i)=>sums[i]+=x);d0.push(groups[0].reduce((s,h)=>s+Number(q[map[h]]),0));d1.push(groups[1].reduce((s,h)=>s+Number(q[map[h]]),0))}
 check(clock.length===8760&&new Set(clock).size===8760,"8760 calendar");sums.forEach(x=>near(x,1898,1e-7));
 const pvRows=pv.trimEnd().split(/\r?\n/).slice(1).map(x=>x.split(",")).filter(x=>x[1]==="SUN-8K-SG05LP2-US-SM2");
 check(pvRows.length===8760,"device source");
 const solar=pvRows.map((x,t)=>{check(x[0]===clock[t]&&[9,10,11,12,13].every(i=>Number(x[i])===0),"unrestricted 27-panel MPP and matching clock");near(Number(x[6]),Number(x[7]));near(Number(x[8]),.8*Number(x[7]));check(Number.isFinite(+x[8])&&+x[8]>=0,"PV");return +x[8]});
 near(solar.reduce((s,x)=>s+x,0),15970.580210438227,1e-6);
 const gross=d0.map((v,t)=>v+d1[t]),eta=.95,eb=Math.sqrt(.95),pmax=Math.min(8,33.4*.88*240/1000),histCh=8.610383666211986,histDis=histCh*eb;
 const hardware=[{id:"P18_B4",panels:18,modules:4},{id:"P27_B5",panels:27,modules:5}];
 const annual=[],traj={},stress=new Set();
 const sum=x=>x.reduce((s,v)=>s+v,0);
 const ranked=(x,n,desc=true)=>Array.from({length:8760},(_,i)=>i).sort((a,b)=>(desc?x[b]-x[a]:x[a]-x[b])||a-b).slice(0,n);
 function bank(d,pv,cap,reserve,bc){
   const f=reserve*cap,cmax=Math.min(bc,histCh),dmax=Math.min(bc,histDis);
   function year(start){let s=start,rows=[];for(let t=0;t<8760;t++){let before=s,a=pv[t],target=Math.min(d[t],pmax),direct=Math.min(a,target/eta),dis=Math.min(Math.max(0,target/eta-direct),dmax,Math.max(0,s-f)*eb),ch=Math.min(Math.max(0,a-direct),cmax,Math.max(0,cap-s)/eb),p=eta*(direct+dis),cu=Math.max(0,a-direct-ch);s+=eb*ch-dis/eb;check(s>=f-1e-8&&s<=cap+1e-8&&ch*dis===0&&p<=d[t]+1e-8,"physical bank bounds");near(a,direct+ch+cu);rows.push([before,s,p,direct,ch,dis,cu,d[t]-p])}return{end:s,rows}}
   let start=f;for(let k=1;k<=30;k++){let x=year(start);if(Math.abs(x.end-start)<=1e-9)return{...x,warm:k};start=x.end}throw Error("cyclic SOC");
 }
 for(const h of hardware)for(const r of [.2,.4,.6])for(const policy of ["EQUAL_SHARED","GROUP_LOCAL"]){
   let cap=h.modules*5.12,bc=Math.min(190,h.modules*50)*44.8/1000,sol=solar.map(x=>x*h.panels/27),da=policy==="EQUAL_SHARED"?gross.map(x=>x/2):d0,db=policy==="EQUAL_SHARED"?gross.map(x=>x/2):d1;
   let A=bank(da,sol,cap,r,bc),B=bank(db,sol,cap,r,bc),k=h.id+"_"+Math.round(r*100)+"_"+policy,ar=A.rows,br=B.rows,ag=ar.map((x,t)=>x[2]+br[t][2]);
   const sums2=j=>sum(ar.map((x,t)=>x[j]+br[t][j]));
   let row={hardware:h.id,policy,reserve:r,hours:8760,panels_total:2*h.panels,pv_kwp:2*h.panels*.435,modules_total:2*h.modules,battery_kwh:2*cap,ac_nameplate_kw:16,per_bank_ac_limit_kw:pmax,per_bank_dc_charge_limit_kw:Math.min(bc,histCh),per_bank_dc_discharge_limit_kw:Math.min(bc,histDis),demand_kwh:sum(gross),pv_dc_kwh:2*sum(sol),inverter_kwh:sums2(2),import_proxy_kwh:sums2(7),curtail_dc_kwh:sums2(6),charge_dc_kwh:sums2(4),discharge_dc_kwh:sums2(5),mean_soc_kwh:sums2(0)/8760,min_bank_soc_kwh:Math.min(...ar.map(x=>x[1]),...br.map(x=>x[1])),max_bank_power_kw:Math.max(...ar.map(x=>x[2]),...br.map(x=>x[2])),warmup_a:A.warm,warmup_b:B.warm,ss_proxy:sums2(2)/sum(gross),historical_import_usd:.29*sums2(7),annual_state_sha256:shaAscii(ar.map((x,t)=>[clock[t],...x,...br[t]].join(",")).join("\n")+"\n")};
   near(row.demand_kwh,row.inverter_kwh+row.import_proxy_kwh,1e-7);
   annual.push(row);traj[k]={A:ar,B:br,sol};
   if(h.id==="P18_B4"&&r===.2){for(const i of ranked(ag,10))stress.add(i);for(const i of ranked(ar.map((x,t)=>Math.abs(x[2]-br[t][2])),10))stress.add(i);for(const i of ranked(ar.map((x,t)=>x[7]+br[t][7]),10))stress.add(i)}
 }
 for(const i of ranked(gross,12))stress.add(i);for(const i of ranked(solar,10))stress.add(i);for(const i of ranked(gross,5,false))stress.add(i);for(const i of [0,8759])stress.add(i);
 const selected=[...stress].sort((a,b)=>a-b),fixtures=[];
 for(const t of selected){for(const r of annual){const k=r.hardware+"_"+Math.round(r.reserve*100)+"_"+r.policy,{A,B,sol}=traj[k];fixtures.push({hour:t,timestamp:clock[t],hardware:r.hardware,policy:r.policy,reserve:r.reserve,gross_kw:gross[t],group_a_kw:d0[t],group_b_kw:d1[t],per_bank_pv_dc_kw:sol[t],soc_a_start:A[t][0],soc_b_start:B[t][0],soc_a_end:A[t][1],soc_b_end:B[t][1],p_a_kw:A[t][2],p_b_kw:B[t][2]})}}
 const csv=rows=>Object.keys(rows[0]).join(",")+"\n"+rows.map(r=>Object.values(r).join(",")).join("\n")+"\n";
 return {annual,selected,fixtures,summaryCSV:csv(annual),fixtureCSV:csv(fixtures),receipt:{stage:"ER55A_MATCHED_BANK_ENERGY_PRECHECK",input_sha256:pins,logical_annual_trajectories:12,community_hours:105120,bank_hours:210240,unique_selected_hours:selected.length,fixture_rows:fixtures.length,new_AC:0,new_LP:0,conditional_candidate_only:true,groups,model:"SUN-8K-SG05LP2-US-SM2",source_clock:"2025 fixed local",summary_sha256:shaAscii(csv(annual)),fixtures_sha256:shaAscii(csv(fixtures))}};
}
const root=process.argv[2]||'.';const read=p=>fs.readFileSync(path.join(root,p),'utf8');const r=runStudy(read("case1/studies/SEEDExchange_StudyA_LocalPreflight_v4/outputs/run_02/household_profiles_2025_excel_35.csv"),read("case1/studies/architecture_comparison/outputs/er53a_candidate_screen/pipeline_3191844541/pv_candidate_hourly.csv"),read("case1/studies/SEEDExchange_StudyA_LocalPreflight_v4/outputs/run_02/fixed_house_to_profile_map.csv"));const dir=process.argv[3];if(!dir)throw Error('Explicit new output directory required');fs.mkdirSync(dir,{recursive:false});fs.writeFileSync(path.join(dir,'summary.csv'),r.summaryCSV);fs.writeFileSync(path.join(dir,'fixtures.csv'),r.fixtureCSV);fs.writeFileSync(path.join(dir,'receipt.json'),JSON.stringify(r.receipt,null,2)+'\n');
