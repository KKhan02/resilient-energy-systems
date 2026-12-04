"""Read-only pinned WP3 QGIS evidence review, no execution of submitted code."""
import ast, calendar, csv, hashlib, io, json, math, re, sqlite3, subprocess, zipfile
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2]
OUT=ROOT/"remote-research/wp3-rsun-qualification"
REF="91765f5ce6952dde81c66017cdaccd511acac92d"
PATH="Research Data/Shehan/Reference_Release_v2/data/PV_siting_rsun_qgis/results.zip"
PIN="19ef7e0c9c43b0e95003ebb1900cbbeb0b318222f742b001a77a56b4a87e37fb"
def ck(v,m):
    if not v:raise ValueError(m)
def sha(b):return hashlib.sha256(b).hexdigest()
def main():
    ck(not OUT.exists(),"fresh output only")
    OUT.mkdir(parents=True)
    subprocess.run(["git","fetch","--depth=1","origin",REF],cwd=ROOT,check=True)
    blob=subprocess.check_output(["git","rev-parse",REF+":"+PATH],cwd=ROOT,text=True).strip()
    ck(blob=="ed6a534b8840c7e6aae76ad5e302ff50dbab6e4f","blob")
    raw=subprocess.check_output(["git","cat-file","blob",blob],cwd=ROOT)
    ck(len(raw)==51478584 and sha(raw)==PIN,"original SHA")
    r=dict(status="WP3_READ_ONLY_INSPECTION_COMPLETE",source_ref=REF,source_sha256=PIN,source_blob=blob,new_AC=0,new_LP=0,limitations=[],raster={},vector={})
    with zipfile.ZipFile(io.BytesIO(raw)) as z:
        ck(z.testzip() is None and len(z.namelist())==52 and len(set(z.namelist()))==52,"archive CRC")
        source=z.read("find_best_solar_sites.py");script=source.decode("utf-8-sig");tree=ast.parse(script)
        (OUT/"submitted_script.txt").write_bytes(source)
        r["script_sha256"]=sha(source);r["script_ast_functions"]=[n.name for n in ast.walk(tree) if isinstance(n,(ast.FunctionDef,ast.AsyncFunctionDef))]
        r["script_relevant_lines"]=[f"{i}: {l.strip()}" for i,l in enumerate(script.splitlines(),1) if re.search(r"r\.sun|glob_rad|turbid|linke|albedo|slope|aspect|calendar|days_in|monthrange|clear.sky|cloud|landcover|distance|buffer|weight|nodata|candidate|threshold|beam|diffuse",l,re.I)][:150]
        r["readme"]=z.read("README.txt").decode("utf-8-sig")
        sites=list(csv.DictReader(io.StringIO(z.read("results/best_sites.csv").decode("utf-8-sig"))))
        ck(len(sites)==5 and len({x["network"] for x in sites})==5,"sites")
        r["sites"]=sites
        # GeoPackage inspect through standard sqlite (read-only connection, no extensions).
        gp=OUT/"inspection_source.gpkg";gp.write_bytes(z.read("el_arenal_solar_siting.gpkg"))
        con=sqlite3.connect(gp.resolve().as_uri()+"?mode=ro",uri=True)
        def ident(x):return '"'+x.replace('"','""')+'"'
        layers=[]
        with con:
            for table,typ,srs in con.execute("select table_name,data_type,srs_id from gpkg_contents"):
                cols=[x[1] for x in con.execute("pragma table_info("+ident(table)+")")]
                count=con.execute("select count(*) from "+ident(table)).fetchone()[0]
                layer=dict(table=table,kind=typ,srs=srs,columns=cols,count=count)
                for col in ["status","transformer","network"]:
                    if col in cols:
                        layer[col+"_counts"]=[list(x) for x in con.execute("select "+ident(col)+",count(*) from "+ident(table)+" group by "+ident(col))]
                layers.append(layer)
        r["vector"]["layers"]=layers
        # Reconstruct point-to-line distances by source status; no route inference.
        try:
            from shapely import wkb
            from shapely.geometry import Point
            from pyproj import Transformer
        except ImportError as e:r["limitations"].append("Vector distance dependency unavailable: "+str(e))
        else:
            layer="lv_lines_5_networks"
            row=con.execute("select column_name,srs_id from gpkg_geometry_columns where table_name=?",(layer,)).fetchone()
            if row is None:r["limitations"].append("LV geometry layer not identified")
            else:
                geom,srs=row
                cols=next(x["columns"] for x in layers if x["table"]==layer)
                ck(srs==32618 and "status" in cols,"expected projected LV status schema")
                keys=[k for k in ("network","transformer","status") if k in cols]
                select=",".join(ident(k) for k in keys+[geom])
                def geometry(b):
                    ck(b[:2]==b"GP","GeoPackage geometry header")
                    envelope=(b[3]>>1)&7
                    ck(envelope in (0,1,2,3,4),"envelope")
                    return wkb.loads(b[8+{0:0,1:32,2:48,3:48,4:64}[envelope]:])
                lines=[(dict(zip(keys,v[:-1])),geometry(v[-1])) for v in con.execute("select "+select+" from "+ident(layer)) if v[-1] is not None]
                tr=Transformer.from_crs(4326,32618,always_xy=True)
                comparisons=[]
                for site in sites:
                    point=Point(*tr.transform(float(site["lon"]),float(site["lat"])))
                    net=site["network"];relevant=[(m,g) for m,g in lines if str(m.get("network",m.get("transformer",net)))==net]
                    same={}
                    for label,items in [("any_selected_network",relevant),("existing_selected_network",[(m,g) for m,g in relevant if str(m["status"]).lower()=="existing"]),("new_selected_network",[(m,g) for m,g in relevant if str(m["status"]).strip().lower() in ("new","new (assumed)")])]:
                        if items:
                            m,g=min(items,key=lambda q:point.distance(q[1]))
                            same[label]=dict(distance_m=point.distance(g),status=m["status"],metadata=m)
                        else:same[label]=None
                    comparisons.append(dict(network=net,reported_m=float(site["dist_to_lv_m"]),nearest=same))
                r["vector"]["nearest_line_comparison"]=comparisons
                if not any(k in keys for k in ("network","transformer")):r["limitations"].append("LV layer has no network attribute; distances pooled across five networks")
        con.close();gp.unlink()
        # Raster readback and independent monthly-weight hypothesis, without reprojection.
        try:
            import numpy as np
            import rasterio
            from rasterio.io import MemoryFile
        except ImportError as e:r["limitations"].append("Raster dependency unavailable: "+str(e))
        else:
            def read(name):
                with MemoryFile(z.read(name)) as mem, mem.open() as ds:
                    a=ds.read(1,masked=True).astype("float64")
                    info=dict(shape=list(a.shape),crs=str(ds.crs),transform=list(ds.transform),nodata=ds.nodata,valid=int(a.count()),min=float(a.min()) if a.count() else None,max=float(a.max()) if a.count() else None,mean=float(a.mean()) if a.count() else None,units=list(ds.units),bounds=list(ds.bounds),resolution=list(ds.res))
                    return a,info,ds.transform,ds.crs
            annual,meta,transform,crs=read("results/annual_sunlight_kwh_m2.tif")
            r["raster"]["annual"]=meta
            names=sorted(n for n in z.namelist() if re.search(r"glob_rad_day\d+\.tif$",n))
            ck(len(names)==12,"12 days")
            weighted=np.zeros(annual.shape);valid=~np.ma.getmaskarray(annual);aligned=True
            daily=[]
            for month,n in enumerate(names,1):
                a,info,t,c=read(n)
                info["name"]=n;info["hypothesis_month_days"]=calendar.monthrange(2025,month)[1];daily.append(info)
                if a.shape!=annual.shape or t!=transform or c!=crs:aligned=False;continue
                valid&=~np.ma.getmaskarray(a);weighted+=a.filled(0)*info["hypothesis_month_days"]/1000
            r["raster"]["daily"]=daily
            r["raster"]["monthly_weight_hypothesis"]={"aligned":aligned,"formula":"sum daily Wh/m2 times 2025 month days / 1000; hypothesis, not source convention"}
            if aligned and valid.any():
                delta=weighted[valid]-annual.data[valid]
                r["raster"]["monthly_weight_hypothesis"].update(valid_cells=int(valid.sum()),mean_difference=float(delta.mean()),max_abs_difference=float(np.abs(delta).max()),rmse=float(np.sqrt(np.mean(delta**2))))
            from rasterio.warp import transform as project
            xx,yy=project("EPSG:4326",crs,[float(s["lon"]) for s in sites],[float(s["lat"]) for s in sites])
            pts=[]
            for site,x,y in zip(sites,xx,yy):
                col,row=(~transform)*(x,y);i,j=math.floor(row),math.floor(col)
                val=None
                if 0<=i<annual.shape[0] and 0<=j<annual.shape[1] and not np.ma.getmaskarray(annual)[i,j]:val=float(annual[i,j])
                reported=float(site["sun_kwh_m2_yr"])
                pts.append(dict(network=site["network"],row=i,col=j,reported=reported,raster_value=val,difference=None if val is None else val-reported))
            r["raster"]["site_readback"]=pts
            for name in ("results/panel_slope_10.tif","results/panel_aspect_270.tif","dem_copernicus30_utm18n_30km.tif","landcover_esa2021_utm18n_5km.tif"):
                _,info,_,_=read(name);r["raster"][name]=info
        r["limitations"].append("Read-only evidence checks; no validation of atmospheric inputs, land rights, surveyed cable routes, phase or construction feasibility. Do not equate irradiation to PV yield.")
    if not r["raster"] or "nearest_line_comparison" not in r["vector"]:r["status"]="WP3_READ_ONLY_INSPECTION_PARTIAL"
    (OUT/"receipt.json").write_text(json.dumps(r,indent=2,allow_nan=False)+"\n",encoding="utf-8")
    print("WP3_QUALIFICATION_RECEIPT "+json.dumps(r,allow_nan=False),flush=True)
if __name__=="__main__":main()
