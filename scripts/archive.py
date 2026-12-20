"""Conservative local adapter for single-board, single-sheet V4 EPRU exports. No live operations."""
import argparse, json, zipfile, hashlib, subprocess, collections
from pathlib import Path
def load(p): return json.loads(Path(p).read_text('utf-8-sig'))
def save(p,obj): Path(p).write_text(json.dumps(obj,ensure_ascii=False,indent=2),'utf-8')
def require(ok,msg):
    if not ok: raise ValueError(msg)
def docs(text):
    out=collections.defaultdict(list)
    seen=set()
    for line in text.splitlines():
        if not line.strip():continue
        h,b=line.split('||',1)
        head=json.loads(h)
        if head['type']=='DOCHEAD':seen=set()
        key=(head['type'],head.get('id'))
        require(key not in seen,'multiple revisions for the same record are unsupported')
        seen.add(key)
        body=b.removesuffix('|')
        if not body: continue # tombstone
        data=json.loads(body)
        if head['type']=='DOCHEAD':
            block=[]
            out[data['docType']].append(block)
        block.append((head,data,line))
    return out
def extract(src):
    with zipfile.ZipFile(src) as z:
        name,=[n for n in z.namelist() if n.endswith('.epru')]
        ds=docs(z.read(name).decode('utf-8-sig'))
    require(all(len(ds[k])==1 for k in ['SCH','SCH_PAGE','BOARD','PCB']),'requires exactly one board, schematic, sheet and PCB')
    return ds
def rows(block,typ):
    d={h.get('id'):b for h,b,_ in block if h['type']==typ}
    require(len(d)==sum(h['type']==typ for h,b,_ in block),'ambiguous record IDs '+typ)
    return d
def attrs(block):
    values=collections.defaultdict(dict)
    for a in rows(block,'ATTR').values():values[a['parentId']][a['key']]=a.get('value')
    return values
def digest(lines):return hashlib.sha256(('\n'.join(lines)+'\n').encode()).hexdigest()
def bridge(root,official):
    root=root.resolve()
    src=root/'baseline.epro2'
    dest=root/'candidate'
    ds=extract(src)
    allowed={'SCH','SCH_PAGE','BOARD','PCB','PANEL','CONFIG','DEVICE','SYMBOL','FOOTPRINT','FONT','BLOB'}
    require(not set(ds)-allowed,'unhandled document types '+str(set(ds)-allowed))
    require(len(ds['PANEL'])<=1 and all(len(p)==2 for p in ds['PANEL']),'nonempty panel unsupported')
    for k,expected in [('SCH','Schematic1'),('SCH_PAGE','P1'),('BOARD','Board1'),('PCB','PCB1')]:
        require(ds[k][0][1][1]['title']==expected,'unsupported name '+k)
    dest.mkdir(exist_ok=False)
    subprocess.run(['node',str(official.resolve()/'scripts/init.js'),'--dir',str(dest),'--name','ReviewCopy'],check=True)
    index=dest/'ReviewCopy.eprj3'
    meta=load(index)
    ids={ds[k][0][0][1]['uuid']:next(iter(meta['profile'][label])) for k,label in
         [('BOARD','boards'),('SCH','schematics'),('SCH_PAGE','sheets'),('PCB','pcbs')]}
    for block in ds['CONFIG']:
        for h,data,_ in block:
            if h['type']=='UNIVERSAL': meta['config']['settings']=data
            if h['type']=='META': meta['config']['defaultSheet']=data.get('defaultSheet','')
    save(index,meta)
    metrics={}
    for file,k,resources in [('sch/Schematic1/Schematic1.ecfg','SCH',[]),
                             ('sch/Schematic1/P1.esch2','SCH_PAGE',['SYMBOL','DEVICE','BLOB']),
                             ('pcb/PCB1.epcb2','PCB',['FOOTPRINT','DEVICE','FONT'])]:
        lines=[]
        for kind in resources+[k]:
            for block in ds[kind]:
                for h,data,line in block:
                    if h['type'] in ('DOCHEAD','META') and kind==k:
                        for old,new in ids.items(): line=line.replace(old,new)
                    lines.append(line)
        target=dest/file
        target.write_bytes(('\n'.join(lines)+'\n').encode())
        readback=docs(target.read_text('utf-8'))
        for kind in resources+[k]:
            orig=[l for block in ds[kind] for h,b,l in block if kind!=k or h['type'] not in ('DOCHEAD','META')]
            got=[l for block in readback[kind] for h,b,l in block if kind!=k or h['type'] not in ('DOCHEAD','META')]
            require(orig==got,kind+' changed during split')
            metrics[file+'#'+kind]={'records':len(got),'sha256':digest(got)}
    save(root/'transfer.json',dict(documents=metrics,new_ids=ids,scope='active records only, excluding main doc headers and metadata, empty panel and thumbnails'))
if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('root',type=Path)
    parser.add_argument('official',type=Path)
    args=parser.parse_args()
    bridge(args.root,args.official)

