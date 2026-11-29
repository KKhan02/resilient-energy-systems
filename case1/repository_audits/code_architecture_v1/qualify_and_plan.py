#!/usr/bin/env python3
"""Qualify frozen inventory and build a review-only relocation/dependency ledger."""
import argparse, base64, csv, hashlib, io, json, re, zipfile
from collections import defaultdict, Counter
from pathlib import Path
import subprocess
import tempfile

SOURCE='bdf020489d8205c35f5351feea60d91ecc8d1c8a'
ARCHIVE_COMMIT='b7f055feb45782522a44e513f9f0cbaedd5e2ec6'
ARCHIVE='case1/repository_audits/consolidation_2026-11-29/REPOSITORY_AUDIT.zip'
SHA='75a59693aae0036b923b5b64713fb4d1272fb0c41e3f7f52a09cedb98527a556'
TEXT_EXT={'.py','.md','.json','.yaml','.yml','.cmd','.bat','.ps1','.sh','.toml','.ini','.cfg','.txt','.ipynb','.html','.xml','.csv'}
CAP=2_000_000

def check(ok,message):
    if not ok: raise ValueError(message)

def git(repo,*args):
    return subprocess.check_output(['git','-C',str(repo),*args],timeout=45)

def read_csv(raw):
    return list(csv.DictReader(io.StringIO(raw.decode('utf-8'))))

def write_csv(path, rows, fields):
    with path.open('w',encoding='utf-8',newline='') as f:
        w=csv.DictWriter(f,fieldnames=fields);w.writeheader();w.writerows(rows)

def authenticate(repo):
    raw=git(repo,'show',ARCHIVE_COMMIT+':'+ARCHIVE)
    check(len(raw)==391057 and hashlib.sha256(raw).hexdigest()==SHA,'Audit archive identity')
    with zipfile.ZipFile(io.BytesIO(raw)) as z:
        check(z.testzip() is None,'ZIP CRC')
        names=z.namelist()
        check(len(names)==len(set(names)) and all('/' not in x and '\\' not in x for x in names),'Archive members')
        manifest=json.loads(z.read('manifest.json'))
        check(set(names)==set(manifest)|{'manifest.json'},'Manifest coverage')
        for n,d in manifest.items():check(hashlib.sha256(z.read(n)).hexdigest()==d,'Member hash '+n)
        tables={n:read_csv(z.read(n)) for n in manifest if n.endswith('.csv')}
        report=json.loads(z.read('repository_summary.json'))
    check(report['commit']==SOURCE,'Frozen source')
    tree={}
    for item in git(repo,'ls-tree','-r','-l','-z',SOURCE).split(b'\0'):
        if not item:continue
        meta,path=item.split(b'\t',1)
        mode,kind,oid,size=meta.decode().split()
        tree[path.decode()]=(mode,kind,oid,int(size) if size.isdigit() else 0)
    rows=tables['tracked_tree.csv']
    check(len(rows)==len(tree)==5343,'Tree count')
    check(len({r['path'] for r in rows})==len(rows),'Unique paths')
    for r in rows:
        check(tree[r['path']]==(r['mode'],r['type'],r['oid'],int(r['bytes'])),'Tree identity '+r['path'])
    files=tables['files.csv']
    check(len(files)==329 and {r['path'] for r in files}=={p for p in tree if p.endswith('.py')},'Python coverage')
    check(all(r['status']=='OK' for r in files),'Python parse')
    groups=defaultdict(list)
    for r in rows:groups[r['oid']].append(r['path'])
    expected={p for g in groups.values() if len(g)>1 for p in g}
    actual={r['path'] for r in tables['identical_blobs.csv']}
    check(actual==expected and len(actual)==len(tables['identical_blobs.csv']),'Identical blob coverage')
    check(sum(len(g)>1 for g in groups.values())==233,'Identical blob groups')
    return tables,report,tree,manifest

def classification(root, is_dir):
    if root=='case1':return 'KEEP_ACTIVE',''
    if root in {'.gitignore','.gitlab-ci.yml','README.md','PROJECT_HANDOVER_LIVE.md','Coordinates San Rafael'}:return 'KEEP_INTERFACE_OR_SOURCE',''
    if not is_dir and re.fullmatch(r'PROJECT_HANDOVER_LIVE_v\d+\.md',root):return 'REVIEW_HISTORICAL_HANDOVER','case1/research_archive/handover_snapshots/'+root
    if not is_dir and root.lower().endswith('.zip'):return 'REVIEW_TRANSFER_ARCHIVE','case1/research_archive/root_transfer_packages/'+root
    if is_dir and root.startswith(('StudyA_','SEEDExchange_StudyA_')):return 'REVIEW_STUDY_EVIDENCE','case1/research_archive/root_study_packages/'+root
    if not is_dir and root.endswith('.py'):return 'REVIEW_SCRIPT_DEPENDENCIES',''
    if is_dir:return 'REVIEW_OTHER_DIRECTORY',''
    return 'REVIEW_OTHER_ROOT_FILE',''

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--repo-root',type=Path,required=True)
    p.add_argument('--outdir',type=Path,required=True)
    a=p.parse_args()
    check(not a.outdir.exists(),'Output exists')
    print('REVIEW_STAGE authenticate',flush=True)
    tables,report,tree,manifest=authenticate(a.repo_root)
    print('REVIEW_STAGE authenticated tree='+str(len(tree))+' members='+str(len(manifest)),flush=True)
    a.outdir.mkdir(parents=True)
    rows=tables['tracked_tree.csv']
    roots=defaultdict(list)
    for r in rows:roots[r['path'].split('/')[0]].append(r)
    subjects=[r for r in roots if r!='case1']
    # Git's native fixed-string grep prefilters eligible text paths in bounded batches.
    # Per-file verification uses a separate bounded subprocess: no persistent pipes.
    refs=[];scanned=[];skipped=[];eligible=[]
    names={x.casefold():x for x in subjects}
    check(len(names)==len(subjects),'Casefold root collisions')
    for r in rows:
        path=r['path']; size=int(r['bytes'])
        if r['extension'] not in TEXT_EXT and path not in {'.gitignore','.gitlab-ci.yml'}:continue
        if size>CAP:
            skipped.append(dict(path=path,reason='SIZE_CAP',bytes=size));continue
        eligible.append(r)
    print('REVIEW_STAGE eligible='+str(len(eligible))+' size_skips='+str(len(skipped)),flush=True)
    by_path={r['path']:r for r in eligible}
    matches=set()
    # Windows command-line limits: use batches of at most 40 paths and 12000 chars.
    with tempfile.TemporaryDirectory() as td:
        pf=Path(td)/'patterns.txt'
        pf.write_text('\n'.join(subjects)+'\n',encoding='utf-8')
        batches=[];batch=[];chars=0
        for r in eligible:
            spec=':(literal)'+r['path']
            if batch and (len(batch)>=40 or chars+len(spec)>12000):
                batches.append(batch);batch=[];chars=0
            batch.append(spec);chars+=len(spec)+3
        if batch:batches.append(batch)
        for bi,batch in enumerate(batches):
            result=subprocess.run(['git','-C',str(a.repo_root),'grep','--threads=2','-F','-i','-l','-z','-a','-f',str(pf),SOURCE,'--',*batch],stdout=subprocess.PIPE,stderr=subprocess.PIPE,timeout=60)
            check(result.returncode in (0,1),'git grep failed '+result.stderr.decode(errors='replace')[:400])
            for item in result.stdout.split(b'\0'):
                if not item:continue
                prefix,path=item.decode('utf-8').split(':',1)
                check(prefix==SOURCE and path in by_path,'Unexpected grep path')
                matches.add(path)
            if bi%10==0 or bi+1==len(batches):
                print(f'REVIEW_GREP {bi+1}/{len(batches)} matched={len(matches)}',flush=True)
    # Verify matches with Unicode casefold. Non-matching eligible files are only
    # native grep screened; their UTF8 decoding is not independently checked.
    for i,path in enumerate(sorted(matches)):
        r=by_path[path];size=int(r['bytes'])
        raw=git(a.repo_root,'cat-file','blob',r['oid'])
        check(len(raw)==size,'Blob size '+path)
        try:s=raw.decode('utf-8-sig')
        except UnicodeDecodeError:
            skipped.append(dict(path=path,reason='MATCHED_NOT_UTF8',bytes=size));continue
        scanned.append(path)
        folded=s.casefold()
        for key,root in names.items():
            n=folded.count(key)
            if n:
                refs.append(dict(root=root,referrer=path,count=n,internal=path==root or path.startswith(root+'/'),kind='SOURCE_OR_CONFIG' if r['extension'] in {'.py','.yml','.yaml','.cmd','.bat','.ps1','.sh','.toml','.ini','.cfg','.ipynb'} else 'TEXT_OR_EVIDENCE'))
        if i%50==0 or i+1==len(matches):
            print(f'REVIEW_VERIFY {i+1}/{len(matches)} refs={len(refs)}',flush=True)
    print('REVIEW_STAGE reference candidates complete',flush=True)
    by=defaultdict(list)
    for r in refs:
        if not r['internal']:by[r['root']].append(r)
    plan=[]
    for root,items in sorted(roots.items()):
        is_dir=any('/' in x['path'] for x in items)
        label,target=classification(root,is_dir)
        rr=by[root]
        code=sum(x['kind']=='SOURCE_OR_CONFIG' for x in rr)
        plan.append(dict(root=root,type='directory' if is_dir else 'file',files=len(items),bytes=sum(int(x['bytes']) for x in items),category=label,proposed_target=target,external_text_referrers=len(rr),external_source_config_referrers=code,decision='KEEP' if label.startswith('KEEP') else 'HOLD_FOR_REVIEW',target_collision=bool(target and (target in tree or any(p.startswith(target+'/') for p in tree)))))
    fields=['root','type','files','bytes','category','proposed_target','external_text_referrers','external_source_config_referrers','decision','target_collision']
    write_csv(a.outdir/'root_relocation_candidates.csv',plan,fields)
    write_csv(a.outdir/'root_reference_candidates.csv',refs,['root','referrer','count','internal','kind'])
    write_csv(a.outdir/'skipped_text_files.csv',skipped,['path','reason','bytes'])
    duplicate_groups=defaultdict(list)
    for r in tables['duplicate_bodies.csv']:duplicate_groups[r['group']].append(r)
    d=[]
    for key,rs in sorted(duplicate_groups.items()):
        d.append(dict(group=key,functions=len(rs),paths=len({r['path'] for r in rs}),categories=';'.join(sorted({r['category'] for r in rs})),names=';'.join(sorted({r['function'] for r in rs})),locations=';'.join(r['path']+':'+r['line'] for r in rs),decision='REVIEW_NOT_EQUIVALENCE'))
    write_csv(a.outdir/'function_duplicate_review.csv',d,['group','functions','paths','categories','names','locations','decision'])
    summary=dict(source=SOURCE,archive_sha256=SHA,member_hashes=len(manifest),tree_entries=len(tree),python_files=len(tables['files.csv']),grep_screened_text_files=len(eligible),grep_matched_files=len(matches),scanned_text_files=len(scanned),skipped_text_files=len(skipped),root_items=len(plan),root_categories=dict(Counter(r['category'] for r in plan)),root_candidates_with_external_source_refs=sum(r['external_source_config_referrers']>0 for r in plan if r['decision']!='KEEP'),root_candidates_with_external_text_refs=sum(r['external_text_referrers']>0 for r in plan if r['decision']!='KEEP'),destination_collisions=sum(r['target_collision'] for r in plan),duplicate_groups=len(d),duplicate_names=[{k:r[k] for k in ('names','functions','categories')} for r in d],limitations=['Native fixed-string grep followed by casefold substring review is conservative; false positives, dynamic paths, locale/encoding differences, binary and large text remain limitations. Nonmatching files are not individually decoded.','Proposed destinations are not permission to move. All review candidates held; no scientific source or outputs changed.'])
    (a.outdir/'review_summary.json').write_text(json.dumps(summary,indent=2)+'\n',encoding='utf-8')
    manifest={f.name:hashlib.sha256(f.read_bytes()).hexdigest() for f in sorted(a.outdir.iterdir())}
    (a.outdir/'manifest.json').write_text(json.dumps(manifest,indent=2)+'\n',encoding='utf-8')
    archive=a.outdir.parent/'RELOCATION_REVIEW.zip'
    check(not archive.exists(),'Archive exists')
    with zipfile.ZipFile(archive,'w',zipfile.ZIP_DEFLATED,compresslevel=9) as z:
        for f in sorted(a.outdir.iterdir()):z.write(f,f.name)
    raw=archive.read_bytes();encoded=base64.b64encode(raw).decode()
    print('REVIEW_REPORT_JSON '+json.dumps(summary,separators=(',',':')))
    print('REVIEW_ARCHIVE_SHA '+hashlib.sha256(raw).hexdigest()+' '+str(len(raw)))
    check(len(encoded)<2_000_000,'Trace transport cap')
    chunks=[encoded[i:i+4000] for i in range(0,len(encoded),4000)]
    for i,c in enumerate(chunks):print(f'REVIEW_CHUNK {i+1}/{len(chunks)} {c}')
    print('REVIEW_COMPLETE')

if __name__=='__main__':main()
