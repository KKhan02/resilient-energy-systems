"""Literature-based cost arithmetic. No outage probability or protection design.
Uses qualified archival and extended duration means; capital-only comparison.
"""
import argparse,json,os
from pathlib import Path
from islanding_long_duration import prior,PRIOR_SHA
from islanding_economics import require,sha,write_csv,write_json,csv_rows
HERE=Path(__file__).resolve().parent
def run(out,duration_path):
    out=Path(out);out.mkdir(parents=True,exist_ok=False)
    r,prev,get=prior();cp=HERE/"islanding_literature_cost_inputs.json";config=json.loads(cp.read_bytes())
    require(config["territories"]==5 and len(config["cost_cases"])==4,"cost scope")
    sources=config["sources"];crf=r["crf"];costs=[]
    for case in config["cost_cases"]:
        if case["apply_upme_allowances"]:
            direct=sum(sources[p]["price"] for p in case["parts"]);u=sources["upme"]
            other=direct*u["other_equipment_tools_transport_fraction"];admin=direct*u["administration_contingencies_profit_fraction"]
        else:direct=sources["installed"][case["installed_price_key"]];other=admin=0
        capital=5*(direct+other+admin)
        costs.append(dict(cost_case=case["id"],territories=5,equipment_or_installed_base_COP_per_territory=direct,other_equipment_tools_transport_COP_per_territory=other,administration_contingency_profit_COP_per_territory=admin,total_CAPEX_COP=capital,annualized_capital_COP=capital*crf,description=case["description"]))
    write_csv(out/"literature_cost_cases.csv",costs)
    source=Path(duration_path);raw=(source/"receipt.json").read_bytes();dr=json.loads(raw)
    require(dr["status"]=="PASS" and dr["source_commit"]==os.environ["CI_COMMIT_SHA"] and dr["pipeline_id"]==os.environ["CI_PIPELINE_ID"] and dr["prior_manifest_sha256"]==PRIOR_SHA,"duration receipt")
    b=(source/"duration_comparison.csv").read_bytes();m=dr["files"]["duration_comparison.csv"];require(len(b)==m["bytes"] and sha(b)==m["sha256"],"duration data hash")
    rows=csv_rows(b);require(len(rows)==88,"duration scope");threshold=[]
    for z in rows:
        # PV-only is ideal-source energy bound, not an installed PV-only alternative.
        if z["configuration"] not in ("Mixed RELEASE","HOLD"):continue
        h=int(z["duration_h"]);e=float(z["mean_served_kWh"]);require(e>0,"served")
        for c in costs:
            for tier,v in r["external_sources"]["values"].items():
                benefit=e*v;count=c["annualized_capital_COP"]/benefit
                threshold.append(dict(assignment=z["assignment"],configuration=z["configuration"],duration_h=h,cost_case=c["cost_case"],capital_COP=c["total_CAPEX_COP"],annualized_capital_COP=c["annualized_capital_COP"],mean_served_kWh_per_event=e,valuation=tier,COP_per_kWh=v,gross_value_COP_per_event=benefit,break_even_events_per_year=count,break_even_hours_per_year=count*h,interpretation="Independent representative starts; threshold not actual annual occurrence or repeated-SOC result"))
    require(len(threshold)==880,"threshold scope")
    write_csv(out/"literature_break_even_duration.csv",threshold)
    scenarios=[]
    for z in csv_rows(get("short_outage/short_outage_economics.csv")):
        if z["configuration"] not in ("Mixed RELEASE","HOLD") or z["exposure"]!="illustrative_1h_2h_mix":continue
        for c in costs:
            annual=float(z["conditional_annual_value_COP"]);e=float(z["mean_annual_served_kWh"])
            scenarios.append(dict(assignment=z["assignment"],configuration=z["configuration"],cost_case=c["cost_case"],valuation=z["valuation"],annual_served_kWh=e,annual_gross_value_COP=annual,capital_COP=c["total_CAPEX_COP"],annualized_capital_COP=c["annualized_capital_COP"],annual_gross_minus_capital_COP=annual-c["annualized_capital_COP"],capital_cost_per_avoided_kWh_COP=c["annualized_capital_COP"]/e,interpretation="Illustrative EPM-system-average exposure, not local observations; matched controller, excludes incremental O&M and other benefits"))
    require(len(scenarios)==80,"mixture scope")
    write_csv(out/"literature_cost_EPM_average_sensitivity.csv",scenarios)
    res=dict(status="PASS",stage="ISLANDING_LITERATURE_COST",source_commit=os.environ["CI_COMMIT_SHA"],pipeline_id=os.environ["CI_PIPELINE_ID"],duration_receipt_sha256=sha(raw),prior_manifest_sha256=PRIOR_SHA,config_sha256=sha(cp.read_bytes()),script_sha256=sha(Path(__file__).read_bytes()),cost_cases=costs,source_scope=config["model_scope"],financial_assumptions=r["financial_assumptions"],rows=len(threshold),exposure_rows=len(scenarios),new_AC=0,new_LP=0,new_energy_events=0,files={p.name:{"sha256":sha(p.read_bytes()),"bytes":p.stat().st_size} for p in sorted(out.iterdir())})
    write_json(out/"receipt.json",res);print("LITERATURE_COST_RECEIPT "+json.dumps(res,allow_nan=False),flush=True)
if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("--output",required=True);p.add_argument("--duration-output",required=True);a=p.parse_args();run(a.output,a.duration_output)
