"""Read-only qualification of the first isolated relocation candidate."""
import argparse, csv, hashlib, io, json, subprocess, tempfile, zipfile
from pathlib import Path

BASE='45c2fd7c9c6357182357b205d014ed3f20e69b3c'
CANDIDATE='e934e82958980a6a6f535182b3f9a358878406cb'
FROZEN='bdf020489d8205c35f5351feea60d91ecc8d1c8a'
DIR='case1/research_archive/handover_snapshots/'
REVIEW='case1/repository_audits/consolidation_2026-11-29/RELOCATION_REVIEW.zip'
REVIEW_SHA='69dfe9ed5c55d1821074aff0b2ee7758d488a572002058f6ce689f21e242be8c'
TEXT=['*.py','*.md','*.json','*.yaml','*.yml','*.cmd','*.bat','*.ps1','*.sh','*.toml','*.ini','*.cfg','*.txt','*.ipynb','*.html','*.xml','*.csv','.gitignore','.gitlab-ci.yml']

def check(ok,why):
    if not ok: raise ValueError(why)
def git(repo,*args):
    return subprocess.check_output(['git','-C',str(repo),*args],timeout=60)
def tree(repo,ref):
    out={}
    for item in git(repo,'ls-tree','-r','-z',ref).split(b'\0'):
        if not item:continue
        meta,path=item.split(b'\t',1)
        mode,kind,oid=meta.decode().split()
        out[path.decode('utf-8')]=(mode,kind,oid)
    return out
def blob(repo,ref,path):
    return git(repo,'show',ref+':'+path)
def sha(raw): return hashlib.sha256(raw).hexdigest()

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--repo-root',type=Path,required=True)
    p.add_argument('--out',type=Path,required=True)
    a=p.parse_args()
    check(not a.out.exists(),'Output exists')
    print('BATCH01_STAGE source and candidate identities',flush=True)
    for ref in [BASE,CANDIDATE,FROZEN]:
        check(git(a.repo_root,'rev-parse',ref+'^{commit}').decode().strip()==ref,'Commit identity')
    check(git(a.repo_root,'rev-parse',CANDIDATE+'^').decode().strip()==BASE,'Candidate parent')
    raw=blob(a.repo_root,BASE,REVIEW)
    check(len(raw)==19974 and sha(raw)==REVIEW_SHA,'Review archive hash')
    with zipfile.ZipFile(io.BytesIO(raw)) as z:
        check(z.testzip() is None,'Review ZIP CRC')
        manifest=json.loads(z.read('manifest.json'))
        check(set(z.namelist())==set(manifest)|{'manifest.json'},'Review coverage')
        for n,h in manifest.items():check(sha(z.read(n))==h,'Review member '+n)
        rows={r['root']:r for r in csv.DictReader(io.StringIO(z.read('root_relocation_candidates.csv').decode()))}
    before,after,frozen=map(lambda r:tree(a.repo_root,r),(BASE,CANDIDATE,FROZEN))
    migration=json.loads(blob(a.repo_root,CANDIDATE,DIR+'MIGRATION_MANIFEST.json'))
    files=migration['files']
    old_names={f'PROJECT_HANDOVER_LIVE_v{i}.md' for i in range(1,7)}
    check(len(files)==6 and {x['old'] for x in files}==old_names,'Batch coverage')
    check(migration['baseline']==BASE and migration['frozen_source']==FROZEN,'Manifest sources')
    expected=before.copy()
    results=[]
    for f in files:
        old,new=f['old'],f['new']
        check(new==DIR+old and new not in before,'Destination')
        check(rows[old]['category']=='REVIEW_HISTORICAL_HANDOVER' and rows[old]['external_text_referrers']=='0' and rows[old]['external_source_config_referrers']=='0','Review eligibility '+old)
        check(before[old]==frozen[old]==(f['mode'],'blob',f['oid']),'Original identity')
        check(after[new]==before[old] and old not in after,'Move identity')
        original=blob(a.repo_root,BASE,old); moved=blob(a.repo_root,CANDIDATE,new)
        check(original==moved,'Exact bytes')
        results.append(dict(old=old,new=new,oid=f['oid'],sha256=sha(moved),bytes=len(moved)))
        expected[new]=expected.pop(old)
    added=[DIR+'README.md',DIR+'MIGRATION_MANIFEST.json']
    for path in added:
        check(path not in before and path in after,'Expected new document')
        expected[path]=after[path]
    check(expected==after,'Unexpected tree changes')
    print('BATCH01_STAGE full current baseline text reference screen',flush=True)
    # Native Git grep reads immutable objects and includes large recognized text.
    # No binary/embedded ZIP references or dynamic path construction resolved.
    with tempfile.TemporaryDirectory() as td:
        pf=Path(td)/'patterns.txt'
        pf.write_text('\n'.join(sorted(old_names))+'\n',encoding='utf-8')
        r=subprocess.run(['git','-C',str(a.repo_root),'grep','--threads=2','-F','-i','-l','-z','-a','-f',str(pf),BASE,'--',*TEXT],stdout=subprocess.PIPE,stderr=subprocess.PIPE,timeout=240)
        check(r.returncode in (0,1),'Native grep failed '+r.stderr.decode(errors='replace')[:400])
        hits=[]
        for item in r.stdout.split(b'\0'):
            if not item:continue
            ref,path=item.decode('utf-8').split(':',1)
            check(ref==BASE and path in before,'Grep result identity')
            if path not in old_names:hits.append(path)
    check(not hits,'External references: '+repr(hits))
    report=dict(status='PASS',baseline=BASE,candidate=CANDIDATE,frozen=FROZEN,review_sha256=REVIEW_SHA,review_member_hashes=len(manifest),moved_files=results,added_documents=added,unchanged_other_paths=len(before)-6,baseline_paths=len(before),candidate_paths=len(after),external_reference_hits=hits,limitations=['Exact filename screen in recognized tracked text only, not binary/archive internals or dynamically constructed names. Original relative-link context preserved at pinned historical commit.'])
    a.out.parent.mkdir(parents=True,exist_ok=True)
    a.out.write_text(json.dumps(report,indent=2)+'\n',encoding='utf-8')
    print('BATCH01_RECEIPT '+json.dumps(report,separators=(',',':')),flush=True)
if __name__=='__main__':main()
