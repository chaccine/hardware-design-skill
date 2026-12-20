"""Read-only comparison of physical net endpoints on a single board with top components."""
from archive import *
import math, csv, re, base64, sys
def pinmap(path):
    page,=load(path)
    pairs=[(p['ref']+'.'+str(p['num']),n['name']) for n in page['nets'] for p in n['pins']]
    require(len(dict(pairs))==len(pairs)>0,'duplicate/missing logical pins')
    return dict(pairs)
def snapshot(root):
    ds=extract(root/'baseline.epro2')
    pcb=ds['PCB'][0];sch=ds['SCH_PAGE'][0]

    for block,file,kind in [(pcb,'pcb/PCB1.epcb2','PCB'),(sch,'sch/Schematic1/P1.esch2','SCH_PAGE')]:
        candidate=docs((root/'candidate'/file).read_text('utf-8'))[kind][0]
        def active(d):return [l for h,b,l in d if h['type'] not in ('DOCHEAD','META')]
        require(active(block)==active(candidate),kind+' record mismatch')
    fp={b[0][1]['uuid']:b for b in ds['FOOTPRINT']}
    pa=attrs(pcb);sa=attrs(sch)
    loc={sa[i].get('Designator'):(c,sa[i]) for i,c in rows(sch,'COMPONENT').items() if sa[i].get('Convert to PCB')=='yes'}
    parts={};pads={};vias=[];u=.0254
    def coord(c):return [c['centerX']*u,c['centerY']*u]
    pc=rows(pcb,'COMPONENT')
    for i,c in pc.items():
        ref=pa[i]['Designator']
        require(c['layerId']==1 and ref not in parts,'bottom placement or duplicate reference')
        sc,a=loc[ref];foot=fp[pa[i]['Footprint']]
        parts[ref]=dict(ref=ref,value=a.get('Value') or a.get('Manufacturer Part') or '',lcsc=a.get('Supplier Part') or '',footprint=next(v['title'] for h,v,_ in foot if h['type']=='META'),x=round(c['x']*u,6),y=round(c['y']*u,6),sx=sc['x'],sy=sc['y'],bom=a.get('Add into BOM'))
    require(set(parts)==set(loc),'component mismatch')
    for k,n in rows(pcb,'PAD_NET').items():
        _,i,num,pid=json.loads(k);c=pc[i];ref=pa[i]['Designator'];name=ref+'.'+num
        f=rows(fp[pa[i]['Footprint']],'PAD')[pid]
        require(name not in pads and num==f['num'],'duplicate or incorrect pad number')
        x,y=coord(f);a=math.radians(c['angle'])
        pt=[parts[ref]['x']+x*math.cos(a)-y*math.sin(a),parts[ref]['y']+x*math.sin(a)+y*math.cos(a)]
        pads[name]=dict(name=name,ref=ref,net=n['padNet'],p=pt,layer=f['layerId'],plated=f.get('plated'),dia=(f.get('hole') or {}).get('width',0)*u,w=f['defaultPad']['width']*u,h=f['defaultPad']['height']*u,via=False)
    for i,t in enumerate(rows(pcb,'VIA').values()):
        vias.append(dict(name='VIA'+str(i+1),net=t['netName'],p=coord(t),dia=t['holeDiameter']*u,w=t['viaDiameter']*u,via=True))
    nets={i:v['net'] for i,v in pads.items()}
    schmap=pinmap(root/'netlist.json');pcbmap=pinmap(root/'pcb.json')
    delta={i:[nets.get(i),schmap.get(i),pcbmap.get(i)] for i in set(nets)|set(schmap)|set(pcbmap) if not (nets.get(i)==schmap.get(i)==pcbmap.get(i))}
    save(root/'diff.json',delta)
    require(not delta and not load(root/'netlist.json')[0]['unconnected'],'net discrepancy or unconnected pins, see diff.json and netlist.json')
    outlines=[v for v in rows(pcb,'POLY').values() if v['layerId']==11]
    require(len(outlines)==1 and outlines[0]['path'][:2]==outlines[0]['path'][-2:],'single closed layer 11 outline required')
    stats=load(root/'board.json')
    require(stats['parse_stats'].get('parse_errors')==0,'epru reader reported parse errors')
    sil=list(rows(pcb,'STRING').values())
    wires=[[v['startX'],v['startY'],v['endX'],v['endY'],sa[v['lineGroup']].get('NET')] for v in rows(sch,'LINE').values()]
    paths=[[v['startX']*u,v['startY']*u,v['endX']*u,v['endY']*u,v['netName'],v['layerId'],v['width']*u] for v in rows(pcb,'LINE').values()]
    holes=[dict(p=coord(v),dia=v['hole']['width']*u) for v in rows(pcb,'PAD').values() if not v.get('plated') and (v.get('hole') or {}).get('holeType')=='ROUND']
    summ=dict(outline=stats['board_outline_mm'],outlineType=outlines[0]['polyType'],parts=len(parts),pins=len(nets),netCount=len(set(nets.values())),viaCount=len(vias),widths_mil=dict(collections.Counter(v['width'] for v in rows(pcb,'LINE').values())),pours=[[x['name'],x['netName'],x['layerId']] for x in rows(pcb,'POUR').values()],filledRecords=len(rows(pcb,'POURED')),padLayers=dict(collections.Counter(v['layer'] for v in pads.values())),npth=len(holes),freeText=len(sil),minText=[min((v[k] for v in sil),default=None) for k in ('fontSize','strokeWidth')])
    save(root/'summary.json',summ)
    with (root/'parts.csv').open('w',encoding='utf-8-sig',newline='') as f:
        w=csv.writer(f);w.writerow(['位号','值或型号','立创编号','实际封装','计入BOM','X mm','Y mm'])
        for ref in sorted(parts,key=lambda ref:re.sub(r'\d+',lambda m:m[0].zfill(6),ref)):
            def safe(v):return "'"+v if isinstance(v,str) and v.startswith(('=','+','-','@')) else v
            w.writerow([safe(parts[ref][k]) for k in ('ref','value','lcsc','footprint','bom','x','y')])
    data=dict(summary=summ,parts=parts,pads=pads,vias=vias,holes=holes,paths=paths,wires=wires,schpins=load(root/'netlist.json')[0]['nets'],silk=sil)
    save(root/'review-data.json',data)
    print(json.dumps(summ,ensure_ascii=False))
    return data
if __name__=='__main__':snapshot(Path(sys.argv[1]))


