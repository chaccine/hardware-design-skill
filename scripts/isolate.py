"""Make a fresh, byte-identical, offline work copy. Do not open this archive in a live workspace."""
from pathlib import Path
import hashlib, json, shutil, sys, zipfile, argparse

def stamp(path):
    p=Path(path)
    s=p.stat()
    with p.open('rb') as f: digest=hashlib.file_digest(f,'sha256').hexdigest()
    return dict(path=str(p.resolve()),size=s.st_size,mtime_ns=s.st_mtime_ns,sha256=digest)

def verify(out):
    m=json.loads((out/'baseline.json').read_text('utf-8'))
    checks={}
    for file,orig in m.items():
        checks[file]=dict(original_unchanged=stamp(orig['path'])==orig,copy_identical=stamp(out/file)['sha256']==orig['sha256'])
    print(json.dumps(checks,ensure_ascii=False,indent=2))
    if not all(all(x.values()) for x in checks.values()): raise SystemExit(2)

if __name__=='__main__':
    a=argparse.ArgumentParser()
    a.add_argument('out',type=Path)
    a.add_argument('--project',type=Path)
    a.add_argument('--gerber',type=Path)
    a.add_argument('--verify',action='store_true')
    p=a.parse_args()
    if p.verify: verify(p.out);sys.exit()
    if not p.project or p.project.suffix.lower()!='.epro2': a.error('Specify --project FILE.epro2')
    p.out.mkdir(parents=True,exist_ok=False)
    manifest={}
    for key,src in [('baseline.epro2',p.project),('fabrication.zip',p.gerber)]:
        if not src: continue
        manifest[key]=stamp(src)
        with src.open('rb') as f,(p.out/key).open('xb') as dst: shutil.copyfileobj(f,dst)
        with zipfile.ZipFile(p.out/key) as z:
            if z.testzip() is not None: raise ValueError('CRC failed')
    (p.out/'baseline.json').write_text(json.dumps(manifest,ensure_ascii=False,indent=2),'utf-8')
    verify(p.out)
