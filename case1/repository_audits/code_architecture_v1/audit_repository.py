"""Read-only pinned repository inventory and trace-transport audit archive."""
import argparse, base64, csv, hashlib, json, zipfile
from collections import Counter, defaultdict
from pathlib import Path, PurePosixPath
from audit_code import git, main as audit, write_csv

def inventory(repo, ref):
    sha=git(repo,'rev-parse','--verify',ref+'^{commit}').decode().strip()
    rows=[]
    for item in git(repo,'ls-tree','-r','-l','-z',sha).split(b'\0'):
        if not item: continue
        meta,path=item.split(b'\t',1)
        mode,kind,oid,size=meta.decode().split()
        path=path.decode('utf-8')
        rows.append(dict(path=path,root=path.split('/')[0] if '/' in path else '(root files)',type=kind,mode=mode,oid=oid,bytes=int(size) if size.isdigit() else 0,extension=PurePosixPath(path).suffix.lower()))
    return sha,rows

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--repo-root',type=Path,required=True)
    p.add_argument('--ref',required=True)
    p.add_argument('--outdir',type=Path,required=True)
    a=p.parse_args()
    sha,rows=inventory(a.repo_root,a.ref)
    audit(['--repo-root',str(a.repo_root),'--ref',sha,'--outdir',str(a.outdir),'--scope','all'])
    blobs=[r for r in rows if r['type']=='blob']
    by=defaultdict(list)
    for r in blobs:by[r['oid']].append(r)
    repeats=[r for group in by.values() if len(group)>1 for r in group]
    fields=['path','root','type','mode','oid','bytes','extension']
    write_csv(a.outdir/'tracked_tree.csv',rows,fields)
    write_csv(a.outdir/'identical_blobs.csv',repeats,fields)
    counts=Counter(r['root'] for r in blobs)
    sizes=Counter()
    for r in blobs:sizes[r['root']]+=r['bytes']
    roots=[dict(root=k,files=v,bytes=sizes[k]) for k,v in sorted(counts.items(),key=lambda z:(-z[1],z[0]))]
    write_csv(a.outdir/'root_inventory.csv',roots,['root','files','bytes'])
    report=json.loads((a.outdir/'summary.json').read_text(encoding='utf-8'))
    report.update(tracked_blobs=len(blobs),other_tree_entries=len(rows)-len(blobs),total_logical_bytes=sum(r['bytes'] for r in blobs),unique_blob_count=len(by),identical_blob_groups=sum(len(g)>1 for g in by.values()),duplicate_logical_bytes=sum((len(g)-1)*g[0]['bytes'] for g in by.values()),root_groups=len(roots),root_top_15=roots[:15],extensions=Counter(r['extension'] for r in blobs).most_common(15),largest_files=[{k:r[k] for k in ('path','bytes')} for r in sorted(blobs,key=lambda r:-r['bytes'])[:12]])
    report['limitations']+=['Identical Git blobs are candidate duplicate storage, not permission to delete or actual repository disk savings','Git LFS pointer sizes are pointer bytes; archive internals excluded']
    (a.outdir/'repository_summary.json').write_text(json.dumps(report,indent=2)+'\n',encoding='utf-8')
    manifest={f.name:hashlib.sha256(f.read_bytes()).hexdigest() for f in sorted(a.outdir.iterdir()) if f.is_file()}
    (a.outdir/'manifest.json').write_text(json.dumps(manifest,indent=2)+'\n',encoding='utf-8')
    zpath=a.outdir.parent/'REPOSITORY_AUDIT.zip'
    if zpath.exists():raise FileExistsError(zpath)
    with zipfile.ZipFile(zpath,'w',zipfile.ZIP_DEFLATED,compresslevel=9) as z:
        for f in sorted(a.outdir.iterdir()):z.write(f,f.name)
    raw=zpath.read_bytes()
    print('AUDIT_REPORT_JSON '+json.dumps(report,separators=(',',':')))
    print('AUDIT_ARCHIVE_SHA '+hashlib.sha256(raw).hexdigest()+' '+str(len(raw)))
    encoded=base64.b64encode(raw).decode('ascii')
    if len(encoded)>2000000:raise ValueError('Trace transport exceeds 2 MB; use artifact')
    chunks=[encoded[i:i+4000] for i in range(0,len(encoded),4000)]
    for i,c in enumerate(chunks):print(f'AUDIT_CHUNK {i+1}/{len(chunks)} {c}')
    print('AUDIT_COMPLETE')

if __name__=='__main__':main()
