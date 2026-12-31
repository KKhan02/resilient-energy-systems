"""Reproduce conditional islanding economics from published course summary values.
Not a simulation, installed quotation or assumed local outage distribution.
Run: python islanding_economics.py
"""
from pathlib import Path
import csv
import numpy as np
import matplotlib.pyplot as plt

out=Path(__file__).parent
# FA55A (3196497196) reference STAR, SURPLUS_EXPORT mean demand and ENS.
# FA57 (3200642377): sum of paired mean ENS reductions for RELEASE territories.
D=176.8110637885071
raw={'A0':(119.28544661343237,93.05104198459257,92.42730853530891,6.524315627732777),
     'A1':(118.03117978504176,89.94836662620436,86.27941696838639,3.4942857947216313)}
# A1 source values checked against outage_portfolios.json; HOLD delta is conditional.
V=2073.83  # UPME December 2026 published estrato 4 benchmark, COP/kWh
CR01=2687.44
r=.08
life=15
crf=r/(1-(1+r)**(-life))
E={}
for a,(pv,release,larger,delta) in raw.items():
    E[a]={'PV-only':D-pv,'Mixed RELEASE':D-release,'HOLD':D-release+delta,'Larger mixed':D-larger}
with (out/'islanding_economic_sensitivity.csv').open('w',newline='') as f:
    w=csv.writer(f);w.writerow(['assignment','configuration','mean_served_kWh_per_24h_start','valuation_COP_per_kWh','hypothetical_24h_events_per_year','annual_ceiling_COP','capital_ceiling_COP_8pct_15yr_no_OM'])
    for a,d in E.items():
        for m,e in d.items():
            for v in (V,CR01,4871.74,8543.89,16919.49):
                for n in (1,5,10):
                    w.writerow([a,m,e,v,n,e*v*n,e*v*n/crf])
plt.rcParams.update({'font.size':11,'axes.spines.top':False,'axes.spines.right':False,'figure.dpi':180,'axes.labelcolor':'#142f45','text.color':'#142f45','xtick.color':'#142f45','ytick.color':'#142f45','svg.fonttype':'none'})
fig,axs=plt.subplots(1,2,figsize=(11.4,4.7),layout='constrained')
x=np.linspace(0,15,151)
colors={'Mixed RELEASE':'#197491','HOLD':'#bd8122'}
for m,col in colors.items():
    lo=min(E[a][m] for a in E); hi=max(E[a][m] for a in E)
    axs[0].fill_between(x,x*lo*V/1e6,x*hi*V/1e6,alpha=.20,color=col)
    axs[0].plot(x,x*(lo+hi)/2*V/1e6,color=col,lw=2,label=m+' (A0–A1 range)')
for cap in (5,10,20):
    y=cap*crf
    axs[0].axhline(y,ls='--',lw=1,color='#7e8890')
    axs[0].text(.25,y+.035,f'{cap} M COP CAPEX',fontsize=9,color='#4c575f')
axs[0].legend(loc='upper left',frameon=False,fontsize=9)
axs[0].set(xlabel='Hypothetical 24-hour outage events/year',ylabel='Annual outage value / cost (M COP/year)',title='A. Annual value at UPME residential proxy',xlim=(0,15),ylim=(0,3))
vals=np.linspace(0,9000,181)
for n,col in [(1,'#197491'),(5,'#bd8122'),(10,'#555f8b')]:
    lo=min(E[a]['HOLD'] for a in E); hi=max(E[a]['HOLD'] for a in E)
    axs[1].fill_between(vals,n*lo*vals/crf/1e6,n*hi*vals/crf/1e6,alpha=.18,color=col)
    axs[1].plot(vals,n*(lo+hi)/2*vals/crf/1e6,color=col,lw=2,label=f'{n} × 24 h/year')
axs[1].axvline(V,ls=':',color='#333',lw=1.5)
axs[1].annotate('UPME estrato 4\n2,073.83 COP/kWh',(V,55),xytext=(V+240,55),fontsize=9,va='top')
axs[1].set(xlabel='Value of served energy (COP/kWh)',ylabel='Maximum incremental capital cost (M COP)',title='B. Affordability ceiling, fixed HOLD',xlim=(0,9000),ylim=(0,72))
axs[1].legend(loc='upper left',frameon=True,facecolor='white',edgecolor='none',framealpha=1,fontsize=9)
for ax in axs: ax.grid(axis='y',alpha=.18);ax.set_axisbelow(True)
fig.suptitle('Conditional islanding economics | reference STAR portfolios',fontsize=15,fontweight='bold',color='#142f45')
fig.text(.5,-.025,'Ideal grid-forming source; uniform 24 h start mean. 8% real discount, 15 years; no incremental O&M. Not local outage probabilities.',ha='center',fontsize=9)
fig.savefig(out/'islanding_economic_sensitivity.svg',bbox_inches='tight',facecolor='white')
fig.savefig(out/'islanding_economic_sensitivity.png',bbox_inches='tight',facecolor='white',dpi=200)
