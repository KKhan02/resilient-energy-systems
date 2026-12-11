function runFixture(){
  // Synthetic service circuit only, no site phase assignment or actual transformer.
  const c=(r=0,i=0)=>[r,i],add=(a,b)=>c(a[0]+b[0],a[1]+b[1]),sub=(a,b)=>c(a[0]-b[0],a[1]-b[1]),mul=(a,b)=>c(a[0]*b[0]-a[1]*b[1],a[0]*b[1]+a[1]*b[0]),conj=a=>c(a[0],-a[1]),abs=a=>Math.hypot(...a),div=(a,b)=>{let d=abs(b)**2;if(d===0)throw Error("zero voltage");return mul(a,conj(b)).map(x=>x/d)},sum=a=>a.reduce(add,c()),scale=(a,b)=>a.map(x=>x*b),check=(ok,msg)=>{if(!ok)throw Error(msg)};
  const E=[c(120),c(0),c(-120)], Z=c(.066,.0032), loop=scale(Z,2), pf=.98, qf=Math.tan(Math.acos(pf));
  const ports=[[0,1],[1,2],[0,2]], power=p=>c(p,p*qf);
  function solve(spec){
    let V=E.map(x=>x.slice()),I,iter;
    function currents(v){let i=[c(),c(),c()];ports.forEach(([a,b],k)=>{let x=conj(div(spec[k],sub(v[a],v[b])));i[a]=add(i[a],x);i[b]=sub(i[b],x)});return i}
    for(iter=1;iter<=200;iter++){I=currents(V);let n=E.map((e,j)=>sub(e,mul(Z,I[j]))),err=Math.max(...n.map((v,j)=>abs(sub(v,V[j]))));V=n;if(err<1e-11)break}
    check(iter<=200,"convergence");I=currents(V);
    const pSource=sum(E.map((e,j)=>mul(e,conj(I[j])))),pLoad=sum(spec),loss=scale(Z,I.reduce((a,x)=>a+abs(x)**2,0));
    const residual=abs(sub(sub(pSource,pLoad),loss)),kcl=abs(sum(I)),kvl=Math.max(...E.map((e,j)=>abs(sub(sub(e,V[j]),mul(Z,I[j])))));
    check(residual<1e-7&&kcl<1e-10&&kvl<1e-9,"balance");
    return {v1:abs(sub(V[0],V[1])),v2:abs(sub(V[1],V[2])),v12:abs(sub(V[0],V[2])),neutralV:abs(V[1]),i1:abs(I[0]),in:abs(I[1]),i2:abs(I[2]),lossW:loss[0],lossvar:loss[1],residualVA:residual,kclA:kcl,kvlV:kvl,iterations:iter};
  }
  function analytical(E,S,Z){const b=E*E-2*mul(Z,conj(S))[0],disc=b*b-4*abs(Z)**2*abs(S)**2;check(disc>=0,"analytical discriminant");return Math.sqrt((b+Math.sqrt(disc))/2)}
  const cases=[["NO_LOAD",0,0,0],...([1000,3000].flatMap(p=>[[`L1_${p}`,p,0,0],[`L2_${p}`,0,p,0],[`BALANCED_${p}`,p/2,p/2,0],[`LL_${p}`,0,0,p],[`MIXED_${p}`,p*.6,p*.2,p*.2]])),["L1_LOAD_LL_GENERATION",1000,0,-500]];
  let rows=[];
  for(const [name,p1,p2,p12] of cases){
    let spec=[power(p1),power(p2),p12<0?c(p12,0):power(p12)],r=solve(spec),err=null;
    if(name==="NO_LOAD"){err=Math.max(Math.abs(r.v1-120),Math.abs(r.v2-120),Math.abs(r.v12-240),r.in)}
    else if(name.startsWith("L1_")&&p12===0)err=Math.abs(r.v1-analytical(120,spec[0],loop));
    else if(name.startsWith("L2_"))err=Math.abs(r.v2-analytical(120,spec[1],loop));
    else if(name.startsWith("LL_"))err=Math.max(Math.abs(r.v12-analytical(240,spec[2],loop)),r.in);
    else if(name.startsWith("BALANCED_"))err=Math.max(Math.abs(r.v1-analytical(120,spec[0],Z)),Math.abs(r.v1-r.v2),r.in,Math.abs(r.v12-analytical(240,sum(spec),loop)));
    if(err!==null)check(err<1e-8,"analytic parity "+name);
    rows.push({case:name,p1_W:p1,p2_W:p2,p12_W:p12,...r,analytic_error:err});
  }
  for(const p of [1000,3000]){const a=rows.find(x=>x.case===`L1_${p}`),b=rows.find(x=>x.case===`L2_${p}`);check(Math.max(Math.abs(a.v1-b.v2),Math.abs(a.v2-b.v1),Math.abs(a.in-b.in),Math.abs(a.lossW-b.lossW))<1e-8,"leg symmetry");}
  return {status:"SYNTHETIC_SERVICE_FIXTURES_PASS",cases:rows.length,analyticCases:rows.filter(x=>x.analytic_error!==null).length,maxAnalyticErrorV:Math.max(...rows.map(x=>x.analytic_error||0)),maxResidualVA:Math.max(...rows.map(x=>x.residualVA)),maxKclA:Math.max(...rows.map(x=>x.kclA)),maxKvlV:Math.max(...rows.map(x=>x.kvlV)),assumptions:{length_m:40,nominalV:[120,240],pf,wire_r_ohm:Z[0],wire_x_ohm:Z[1],source:"ideal centre-tapped secondary",neutral:"explicit intact conductor, reference only at ideal source; no earth current",impedance:"diagonal, equal wire impedances, half legacy loop R and X; illustrative only"},rows}
}
console.log(JSON.stringify(runFixture(),null,2));
