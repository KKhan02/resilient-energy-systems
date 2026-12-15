"""Overnight batch: registered exact publication and durable checkpoint mirror."""
import json,os,sys,subprocess
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[3]))
from case1.workflows import runner_signed_publication_v1 as pub
def check(ok,msg):
    if not ok:raise ValueError(msg)
def emit(tag,x):
    print(tag+' '+json.dumps(x,allow_nan=False),flush=True)
class Output:
    def __init__(self,mode):
        self.pid=pub.gate();self.mode=mode;self.files={}
        self.out=pub.ROOT/'remote-research'/mode
        self.durable=Path(r'C:\Users\ResearchRunner\SEEDExchange-Recovery')/('OVERNIGHT-'+self.pid)/mode
        self.out.mkdir(parents=True,exist_ok=False);self.durable.mkdir(parents=True,exist_ok=False)
    def save(self,name,b):
        check('/' not in name and '\\' not in name and name not in self.files,'file identity')
        self.files[name]=b
        for folder in (self.out,self.durable):
            tmp=folder/(name+'.tmp');tmp.write_bytes(b);tmp.replace(folder/name)
            check(pub.sha((folder/name).read_bytes())==pub.sha(b),'checkpoint bytes')
        emit('OVERNIGHT_CHECKPOINT',dict(mode=self.mode,name=name,bytes=len(b),sha256=pub.sha(b)))
    def finish(self,receipt):
        receipt.update(pipeline=self.pid,source_commit=os.environ['ER_NEXT_SOURCE_SHA'],output_sha256={k:pub.sha(v) for k,v in self.files.items()})
        self.save('receipt.json',pub.canonical(receipt))
        prefix=pub.destination(self.mode,self.pid);data={prefix+n:b for n,b in self.files.items()}
        data[prefix+'publication_manifest.json']=pub.canonical(dict(schema='registered_signed_publication_v1',mode=self.mode,pipeline_id=self.pid,execution_commit=os.environ['CI_COMMIT_SHA'],destination=pub.DESTINATION,new_AC=0,new_LP=0,files={n:dict(bytes=len(b),sha256=pub.sha(b)) for n,b in data.items()}))
        emit('OVERNIGHT_RECEIPT',receipt)
        pub.publish_exact(self.mode,prefix,data,self.pid)
def snapshot():
    # Fetch only immutable output snapshot, never change the pinned executable checkout.
    subprocess.run(['git','fetch','--no-tags','--depth=1','origin',pub.DESTINATION],cwd=pub.ROOT,check=True,timeout=900)
    return subprocess.check_output(['git','rev-parse','FETCH_HEAD'],cwd=pub.ROOT,timeout=30).decode().strip()
def from_snapshot(commit,prefix,pipeline,execution,source,mode,known_hash=None):
    def blob(n):return subprocess.check_output(['git','show',commit+':'+prefix+n],cwd=pub.ROOT,timeout=60)
    b=blob('publication_manifest.json');m=json.loads(b)
    if known_hash:check(pub.sha(b)==known_hash,'known manifest SHA')
    check(m['pipeline_id']==pipeline and m['execution_commit']==execution and m['destination']==pub.DESTINATION and m['mode']==mode,'manifest identity')
    raw={}
    for path,q in m['files'].items():
        check(path.startswith(prefix) and '/' not in path[len(prefix):],'path scope')
        n=path[len(prefix):];x=blob(n);check(len(x)==q['bytes'] and pub.sha(x)==q['sha256'],'exact member');raw[n]=x
    rec=json.loads(raw['receipt.json']);check(rec['source_commit']==source and rec['output_sha256']=={n:pub.sha(x) for n,x in raw.items() if n!='receipt.json'},'producer identity/member hashes')
    return raw,rec,pub.sha(b)
