function runRadial(){
 const C=(r=0,i=0)=>[r,i],A=(a,b)=>C(a[0]+b[0],a[1]+b[1]),D=(a,b)=>C(a[0]-b[0],a[1]-b[1]),M=(a,b)=>C(a[0]*b[0]-a[1]*b[1],a[0]*b[1]+a[1]*b[0]),K=a=>C(a[0],-a[1]),B=a=>Math.hypot(...a),Q=(a,b)=>M(a,K(b)).map(x=>x/(B(b)**2)),S=(a,k)=>a.map(x=>x*k),sum=a=>a.reduce(A,C()),assert=(ok,m)=>{if(!ok)throw Error(m)};
 const E=[C(120),C(),C(-120)], ports=[[0,1],[1,2],[0,2]], pf=.98,qf=Math.tan(Math.acos(pf)),Z=C(.066,.0032);
 const zero=()=>[C(),C(),C()],flat=()=>E.map(v=>v.slice()),pq=p=>C(p,p*qf);
 const edges=[{u:0,v:1},{u:1,v:2},{u:1,v:3}];
 function run(name,loads,nf=1,links=edges){
  const n=loads.length;assert(links.length===n-1&&links.every(e=>e.u<e.v),"ordered radial tree");
  const z=[Z,S(Z,nf),Z];
  function loadI(v){return loads.map((ps,j)=>{let i=zero();ports.forEach(([a,b],k)=>{if(B(ps[k])===0)return;const x=K(Q(ps[k],D(v[j][a],v[j][b])));i[a]=A(i[a],x);i[b]=D(i[b],x)});return i})}
  function sweep(){
   let v=Array.from({length:n},flat),it=0;
   for(it=1;it<=300;it++){
    const i=loadI(v);for(const {u,v:w} of [...links].reverse())for(let k=0;k<3;k++)i[u][k]=A(i[u][k],i[w][k]);
    const nv=Array.from({length:n},flat);
    for(const {u,v:w} of links)for(let k=0;k<3;k++)nv[w][k]=D(nv[u][k],M(z[k],i[w][k]));
    const err=Math.max(...nv.flatMap((vs,j)=>vs.map((x,k)=>B(D(x,v[j][k])))));v=nv;if(err<1e-11)return {v,it};
   }throw Error("sweep nonconvergence "+name)
  }
  // Separate finite-difference Newton solution of nodal KCL, no tree summation.
  function unpack(x){return [flat(),...Array.from({length:n-1},(_,j)=>Array.from({length:3},(_,k)=>C(x[6*j+2*k],x[6*j+2*k+1])))]}
  function residual(x){
    const v=unpack(x),i=loadI(v);
    for(const {u,v:w} of links)for(let k=0;k<3;k++){const a=Q(D(v[u][k],v[w][k]),z[k]);i[u][k]=A(i[u][k],a);i[w][k]=D(i[w][k],a)}
    return i.slice(1).flat(2)
  }
  function linear(a,b){
   const m=b.length,g=a.map((r,j)=>[...r,b[j]]);
   for(let j=0;j<m;j++){let p=j;for(let i=j+1;i<m;i++)if(Math.abs(g[i][j])>Math.abs(g[p][j]))p=i;[g[j],g[p]]=[g[p],g[j]];assert(Math.abs(g[j][j])>1e-12,"singular nodal Jacobian");const d=g[j][j];for(let k=j;k<=m;k++)g[j][k]/=d;for(let i=0;i<m;i++)if(i!==j){const t=g[i][j];for(let k=j;k<=m;k++)g[i][k]-=t*g[j][k]}}
   return g.map(r=>r[m])
  }
  function newton(){
    let x=Array.from({length:n-1},()=>flat().flat()).flat(),it;
    for(it=1;it<=50;it++){
      const r=residual(x);if(Math.max(...r.map(Math.abs))<1e-10)return {v:unpack(x),it};
      const h=1e-5,columns=x.map((_,j)=>{let a=x.slice(),b=x.slice();a[j]+=h;b[j]-=h;const u=residual(a),v=residual(b);return u.map((t,k)=>(t-v[k])/(2*h))});
      const J=r.map((_,i)=>columns.map(col=>col[i])),dx=linear(J,r.map(v=>-v));x=x.map((v,j)=>v+dx[j]);
    }throw Error("nodal Newton nonconvergence "+name)
  }
  const a=sweep(),b=newton(),v=a.v,delta=Math.max(...v.flatMap((w,j)=>w.map((x,k)=>B(D(x,b.v[j][k])))));assert(delta<1e-8,"solver voltage mismatch "+name);
  const currents=links.map(({u,v:w})=>z.map((zz,k)=>Q(D(v[u][k],v[w][k]),zz)));
  const branch=links.map(({u,v:w},j)=>{const I=currents[j];return {from:u,to:w,i1:B(I[0]),neutralA:B(I[1]),i2:B(I[2]),lossW:I.reduce((s,x,k)=>s+z[k][0]*B(x)**2,0),lossvar:I.reduce((s,x,k)=>s+z[k][1]*B(x)**2,0)}});
  let maxCurrentDelta=0;links.forEach(({u,v:w},j)=>z.forEach((zz,k)=>{maxCurrentDelta=Math.max(maxCurrentDelta,B(D(currents[j][k],Q(D(b.v[u][k],b.v[w][k]),zz))))}));assert(maxCurrentDelta<1e-7,"branch current parity");
  const sourceI=zero();links.forEach(({u},j)=>{if(u===0)currents[j].forEach((x,k)=>sourceI[k]=A(sourceI[k],x))});
  const source=sum(E.map((x,k)=>M(x,K(sourceI[k])))),demand=sum(loads.flat()),loss=C(branch.reduce((s,x)=>s+x.lossW,0),branch.reduce((s,x)=>s+x.lossvar,0)),balance=B(D(D(source,demand),loss));
  const kcl=Math.max(...residual(v.slice(1).flat(2)).map(Math.abs));assert(balance<1e-6&&kcl<1e-8,"closure "+name);
  const nodes=v.map((w,j)=>({node:j,v1:B(D(w[0],w[1])),v2:B(D(w[1],w[2])),v12:B(D(w[0],w[2])),neutralV:B(w[1])}));
  return {name,neutral_factor:nf,loadW:demand[0],loadvar:demand[1],sourceW:source[0],sourcevar:source[1],minLegV:Math.min(...nodes.slice(1).flatMap(x=>[x.v1,x.v2])),maxLegV:Math.max(...nodes.slice(1).flatMap(x=>[x.v1,x.v2])),minLLV:Math.min(...nodes.slice(1).map(x=>x.v12)),maxNeutralV:Math.max(...nodes.map(x=>x.neutralV)),maxNeutralA:Math.max(...branch.map(x=>x.neutralA)),lossW:loss[0],lossvar:loss[1],sweepIterations:a.it,newtonIterations:b.it,maxSolverVoltageDeltaV:delta,maxSolverCurrentDeltaA:maxCurrentDelta,maxNodalKclA:kcl,powerResidualVA:balance,nodes,branch,inputs:{loads,links,z},phasors:{sweepV:a.v,newtonV:b.v,branchI:currents}};
 }
 const empty=()=>[C(),C(),C()],caseLoads=(a,b)=>[empty(),empty(),a,b],L=(x,y,z)=>[pq(x),pq(y),pq(z)];
 const rows=[run("NO_LOAD",caseLoads(L(0,0,0),L(0,0,0))),run("ALL_240V",caseLoads(L(0,0,2000),L(0,0,1000))),run("BALANCED_120V",caseLoads(L(1000,1000,0),L(500,500,0))),run("UNEQUAL_75_25",caseLoads(L(1500,500,0),L(750,250,0))),run("UNEQUAL_25_75",caseLoads(L(500,1500,0),L(250,750,0))),run("ALL_L1",caseLoads(L(2000,0,0),L(1000,0,0))),run("ALL_L2",caseLoads(L(0,2000,0),L(0,1000,0))),run("SEPARATE_LEGS",caseLoads(L(2000,0,0),L(0,1000,0))),run("MIXED_120_240",caseLoads(L(1000,500,500),L(250,250,500))),run("MIXED_WITH_LL_DER",caseLoads([pq(1000),pq(500),A(pq(500),C(-1000))],L(250,250,500))),run("UNEQUAL_75_25_N2",caseLoads(L(1500,500,0),L(750,250,0)),2),run("ALL_L1_N2",caseLoads(L(2000,0,0),L(1000,0,0)),2)];
 const get=n=>rows.find(x=>x.name===n);let balancedDelta=0;get("ALL_240V").nodes.forEach((n,j)=>{const m=get("BALANCED_120V").nodes[j];balancedDelta=Math.max(balancedDelta,Math.abs(n.v1-m.v1),Math.abs(n.v2-m.v2),Math.abs(n.v12-m.v12))});assert(balancedDelta<1e-8&&get("BALANCED_120V").maxNeutralA<1e-8,"balanced reduction");
 let swap=0;for(const [x,y] of [["ALL_L1","ALL_L2"],["UNEQUAL_75_25","UNEQUAL_25_75"]])get(x).nodes.forEach((n,j)=>{const m=get(y).nodes[j];swap=Math.max(swap,Math.abs(n.v1-m.v2),Math.abs(n.v2-m.v1),Math.abs(n.v12-m.v12),Math.abs(n.neutralV-m.neutralV))});assert(swap<1e-8,"leg symmetry");
 const single=run("SERVICE_REDUCTION",[empty(),L(1000,0,0)],1,[{u:0,v:1}]);const serviceDelta=Math.max(Math.abs(single.minLegV-118.87856853642228),Math.abs(single.maxNeutralA-8.583617516833332),Math.abs(single.lossW-9.725560637138019));assert(serviceDelta<1e-7,"previous service parity");rows.push(single);
 return {status:"P2_RADIAL_SYNTHETIC_PASS",cases:rows.length,radial_cases:12,service_reduction:1,balancedDeltaV:balancedDelta,legSwapDeltaV:swap,previousServiceMaxDelta:serviceDelta,maxSolverVoltageDeltaV:Math.max(...rows.map(r=>r.maxSolverVoltageDeltaV)),maxSolverCurrentDeltaA:Math.max(...rows.map(r=>r.maxSolverCurrentDeltaA)),maxPowerResidualVA:Math.max(...rows.map(r=>r.powerResidualVA)),maxNodalKclA:Math.max(...rows.map(r=>r.maxNodalKclA)),assumptions:{topology:"source--junction--two branches to leaves, 40m each",source:"ideal 120/240 V center tap, no transformer leakage",conductor_Z_ohm:[.066,.0032],neutral_multiplier:[1,2],pf,mutual:"zero, illustrative",earthing:"source reference only; no earth-current paths",demand:"synthetic 2kW and 1kW at leaf nodes; no site inference"},rows};
}
console.log(JSON.stringify(runRadial(),null,2));
