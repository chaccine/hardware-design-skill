"""Compare CLI readback with archived PCB, and optionally a teardrop plan / earlier native line dump."""
from archive import *
import base64,sys,math
def match(root,prior=None,plan=None):
    raw=load(root/'probe.raw.json')
    require(raw['ok'],'client failed')
    d=raw['value']
    uid,=load(root/'candidate/ReviewCopy.eprj3')['profile']['pcbs']
    require(d['pcb']==uid,'identity mismatch')
    if 'zip' in d:
        payload=base64.b64decode(d.pop('zip'),validate=True)
        out=root/'client.zip'
        if out.exists():require(out.read_bytes()==payload,'use a new run directory')
        else:out.write_bytes(payload)
        with zipfile.ZipFile(out) as z:
            require(z.testzip() is None,'bad archive')
            if (root/'fabrication.zip').exists():
                with zipfile.ZipFile(root/'fabrication.zip') as old:
                    diffs={n:z.read(n)==old.read(n) if n in old.namelist() and n in z.namelist() else False for n in set(z.namelist())|set(old.namelist())}
                    save(root/'member-equality.json',diffs)
    lines={a[0]:a[1:] for a in d['lines']}
    board=load(root/'board.json')
    archive={x['id']:x for x in board['lines']}
    def eq(a,b):return a[:2]==b[:2] and max(abs(i-j) for i,j in zip(a[2:],b[2:]))<.002
    result={'clientCount':len(lines),'archiveCount':len(archive),'drc':d['passed'],'counts':d['counts']}
    require(len(lines)==len(d['lines']) and set(lines)<=set(archive),'unexpected IDs')
    for i,l in lines.items():
        t=archive[i]
        require(eq(l,[t['net'],t['layer_id'],*[x/.0254 for x in t['start_mm']+t['end_mm']],t['width_mm']/.0254]) or
                (l[:2]==[t['net'],t['layer_id']] and max(abs(a*.0254-b) for a,b in zip(l[2:],t['start_mm']+t['end_mm']+[t['width_mm']]))<.0002),'archive geometry mismatch '+i)
    absent=set(archive)-set(lines)
    result.update(unreturned=len(absent),max_unreturned_mm=max([archive[i]['length_mm'] for i in absent],default=0))
    if prior:
        old=load(prior)['result']['lines']
        result['prior_match']=len(lines)==len(old) and all(x['primitiveId'] in lines and eq(lines[x['primitiveId']],[x[k] for k in ('net','layer','startX','startY','endX','endY','lineWidth')]) for x in old)
    if plan:
        matched={};unmatched=[]
        for t in load(plan)['lines']:
            a,b=t['from'],t['to']
            err,key=min(((min(max(math.dist(a,l[2:4]),math.dist(b,l[4:6])),max(math.dist(a,l[4:6]),math.dist(b,l[2:4])))*.0254,i)for i,l in lines.items() if l[:2]==[t['net'],t['layer']]),default=(999,None))
            if err<.002:
                require(key not in matched,'ambiguous plan')
                matched[key]=(t['reason'],t['layer'])
            else:unmatched.append(t['reason'])
        result.update(matched_teardrop_segments=len(matched),matched_pairs=sum(v//2 for v in collections.Counter(matched.values()).values()),unmatched_plan=unmatched)
    save(root/'client-summary.json',result)
    print(result)
    require(result['drc'] is True and result.get('prior_match',True),'client DRC or prior line comparison failed')
if __name__=='__main__': match(Path(sys.argv[1]),*sys.argv[2:])


