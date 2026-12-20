"""Local read-only audit of the specific exported EasyEDA Pro 4.1.97 Gerber dialect.
Strictly fails on unknown exposures. Does not invoke EDA or write fabrication data."""
from archive import load,save,require,Path,zipfile,hashlib
from types import SimpleNamespace
from math import dist, hypot
from collections import defaultdict
import math, sys, re, json
if not __debug__:raise RuntimeError('Run without -O, assertions enforce supported format')
def rnd(p,k=4):return [round(x,k)for x in p]
def nearest(nodes,p):return min(((dist(n['p'],p),n)for n in nodes),key=lambda q:q[0])
import shapely as sh
from shapely.geometry import Point,LineString,Polygon,box
from shapely.ops import nearest_points
from shapely import STRtree
from functools import reduce
Q=48
def buf(g,r):return g.buffer(r,quad_segs=Q)
def drills(s):
 assert 'METRIC' in s
 d={};a=[]
 for l in s.splitlines():
  if l.startswith('T') and 'C' in l:k,v=l.split('C');d[k]=float(v)
  elif l.startswith('T'):dia=d[l]
  elif l.startswith('X'):
   x,y=l[1:].split('Y');a.append(([float(x),float(y)],dia))
 return a
def gbr(b,end):
 name,=[n for n in b.z.namelist() if n.endswith('.'+end)]
 data=b.z.read(name).decode()
 assert ('%LPC' not in data or end=='GTO') and '%FSLAX45Y45*%' in data and '%MOMM*%'in data
 apertures={k:(t,list(map(float,u.split('X'))))for k,t,u in re.findall(r'%ADD(\d+)([a-zA-Z]+),([-.\dX]+)\*%',data)}
 section=None;region=False;pts=[];poly=[];shapes=[];flashes=[];tracks=[];contours=[];widths=defaultdict(set)
 def flush():
  if len(pts)>1:
   if region:poly.append(pts[:])
   else:
    assert kind=='C'
    widths[section].add(dia)
    if end=='GKO':contours.append(pts[:])
    if section=='Track':tracks.append((pts[:],dia))
    shapes.append(buf(LineString(pts),dia/2))
  pts.clear()
 clear_at=None
 for l in data.splitlines():
  if l=='%LPC*%':
   assert clear_at is None
   flush();clear_at=len(shapes);continue
  if l=='%LPD*%':
   flush()
   if clear_at is not None:
    cut=sh.union_all(shapes[clear_at:]);shapes=shapes[:clear_at]
    for j in STRtree(shapes).query(cut,predicate='intersects'):shapes[j]=shapes[j].difference(cut)
    clear_at=None
   continue
  if not l or l.startswith(('%','G04','G75','M02')):
   if l.startswith('G04 ')and ' Start*'in l:flush();section=l.split()[1]
   continue
  if l=='G36*':flush();region=True;poly=[];continue
  if l=='G37*':
   flush();region=False;ps=[]
   for ring in poly:
    assert dist(ring[0],ring[-1])<.00002
    g=Polygon(ring)
    if not g.is_valid:
     p=g.buffer(0)
     assert abs(g.area-p.area)<.0001,(g.area,p.area)
     g=p
    ps.append(g)
   shapes.append(reduce(lambda a,b:a.symmetric_difference(b),ps))
   continue
  if l.startswith('G54D'):
   flush();kind,vals=apertures[l[4:-1]];dia=vals[0];continue
  m=re.fullmatch(r'G0([123])X(-?\d+)Y(-?\d+)(?:I(-?\d+)J(-?\d+))?D0([123])\*',l)
  assert m,l
  mode,x,y,I,J,act=m.groups();p=(int(x)/1e5,int(y)/1e5)
  if act=='3':
   flush();x,y=p
   if kind=='C':f=buf(Point(p),dia/2)
   elif kind=='R':f=box(x-dia/2,y-vals[1]/2,x+dia/2,y+vals[1]/2)
   elif kind=='RoundRect':
    w,h=abs(vals[1]),abs(vals[2]);assert [w,h]==list(map(abs,vals[3:5]))
    f=buf(box(x-w,y-h,x+w,y+h),dia/2)
   else:raise ValueError(kind)
   flashes.append((p,f,kind,vals))
   if not (end in ('GTL','GBL') and any(abs(dia-d)<.0002 and dist(p,c)<.0002 for c,d in b.npth)):shapes.append(f)
   continue
  if act=='2':flush();pts.append(p);continue
  if mode!='1':
   x0,y0=pts[-1];cx=x0+int(I)/1e5;cy=y0+int(J)/1e5
   start=math.atan2(y0-cy,x0-cx);stop=math.atan2(p[1]-cy,p[0]-cx);r=hypot(cx-x0,cy-y0)
   sweep=((stop-start)%(2*math.pi) or 2*math.pi)if mode=='3'else -((start-stop)%(2*math.pi) or 2*math.pi)
   count=1+math.ceil(abs(sweep)*max(48,math.sqrt(r/.0005)))
   for j in range(1,count):
    t=start+sweep*j/count;pts.append((cx+r*math.cos(t),cy+r*math.sin(t)))
  pts.append(p)
 flush()
 return dict(shapes=shapes,flashes=flashes,tracks=tracks,contours=contours,widths={k:sorted(d)for k,d in widths.items()})
def xysh(g):return [g.x,g.y]
def gap(g1,g2):
 a,b=nearest_points(g1,g2)
 return dict(gap=round(a.distance(b),6),p=rnd(xysh(a),5),q=rnd(xysh(b),5))
def un(g):
 return sh.union_all(g)
def build(b):
 b.npth=drills(b.z.read('Drill_NPTH_Through.DRL').decode())
 b.pth=drills(b.z.read('Drill_PTH_Through.DRL').decode())
 assert len(b.npth)==len(b.holes) and len(b.npth)>0
 for p,d in b.npth:
  delta,n=nearest(b.holes,p);assert delta<.002 and abs(n['dia']-d)<.0002
 assert len(set(tuple(p) for p,d in b.npth))==len(b.holes)
 assert len(b.pth)==len(b.nodes)
 dr=[]
 for p,d in b.pth:
  delta,n=nearest(b.nodes,p);assert delta<.002 and abs(n['dia']-d)<.0002,(p,d,n)
  dr.append(dict(name=n['name'],net=n['net'],p=p,dia=d,via=n['via']))
 assert len(set(t['name']for t in dr))==len(dr)
 b.drills=dr
 for j,(p,d) in enumerate(sorted(b.npth)):dr.append(dict(name=f'M{j+1}',net='NPTH',p=p,dia=d,via=False))
 b.dnames={t['name']:t for t in dr}
 ko=gbr(b,'GKO')['contours']
 assert len(ko)==1 and dist(ko[0][0],ko[0][-1])<.0001
 b.border=Polygon(ko[0]);assert b.border.is_valid
 b.cu={};b.fl={};b.art={};b.pieces={}
 stats=dict(version=b.v,gerber_sha256=b.fabhash,pcb_pin_count=len(b.padnets),pth=len(b.pth),npth=b.npth,layers={},outline=rnd(b.border.bounds,5),area=round(b.border.area,5),shapely=sh.__version__)
 parents={n['name']:n['name']for n in b.nodes}
 def root(n):
  while n!=parents[n]:parents[n]=parents[parents[n]];n=parents[n]
  return n
 for layer,end in [(1,'GTL'),(2,'GBL')]:
  a=gbr(b,end);b.art[layer]=a
  b.fl[layer]={}
  for p,f,k,vals in a['flashes']:
   delta,n=nearest(dr,p);assert delta<.003,(p,n);b.fl[layer][n['name']]=f
  assert len(b.fl[layer])==len(dr)
  copper=un(a['shapes']);assert copper.is_valid
  parts=list(sh.get_parts(copper));idx=STRtree(parts);group=defaultdict(list);b.pieces[layer]=parts
  for node in b.nodes:
   n=node['name'];pt=Point(b.dnames[n]['p'])
   i,=idx.query(pt,predicate='intersects')
   group[i].append(n)
  unconnected=[];b.cu[layer]=defaultdict(list)
  for i,g in enumerate(parts):
   if not group[i]:
    unconnected.append(dict(area=round(g.area,6),bounds=rnd(g.bounds)));continue
   for n in group[i][1:]:parents[root(n)]=root(group[i][0])
   names={b.dnames[n]['net']for n in group[i]}
   b.cu[layer]['/'.join(sorted(names))].append(g)
  b.cu[layer]={n:un(parts) for n,parts in b.cu[layer].items()}
  stats['layers'][layer]=dict(parts=len(parts),floating=unconnected,track_width_mm=a['widths']['Track'],tracks=len(a['tracks']),copper_area=round(copper.area,3),ground_area=round(b.cu[layer]['GND'].area,3),ground_parts=len(sh.get_parts(b.cu[layer]['GND'])))
 groups=defaultdict(set);nets=defaultdict(set)
 for p in b.nodes:
  n=p['name'];groups[root(n)].add(p['net']);nets[p['net']].add(root(n))
 stats.update(islands=len(groups),shorts=[sorted(x)for x in groups.values() if len(x)>1],splits=[n for n,x in nets.items()if len(x)>1])
 stats['min_edge_mm']=min(k.distance(b.border.exterior) for v in b.cu.values() for k in v.values())
 stats['covered']=all(b.border.covers(k) for v in b.cu.values() for k in v.values())
 stats['min_clearance_mm']=min(g.distance(h) for v in b.cu.values() for n,g in v.items() for m,h in v.items() if n<m)
 b.cam=stats
 return stats

def calculate(root,name):
 data=load(root/'review-data.json')
 pads=data['pads']
 assert all(x['layer']==12 and x['plated'] for x in pads.values())
 src=root/name
 with zipfile.ZipFile(src) as z:
  assert z.testzip() is None
  b=SimpleNamespace(z=z,v=name,holes=data['holes'],nodes=list(pads.values())+data['vias'],padnets=pads,fabhash=hashlib.sha256(src.read_bytes()).hexdigest())
  r=build(b)
  outline=data['summary']['outline']
  assert max(abs(x-outline[k]) for x,k in zip(r['outline'],['min_x_mm','min_y_mm','max_x_mm','max_y_mm']))<.003
  r['probe']='not supplied'
  if 'FlyingProbeTesting.json' in z.namelist():
   pins=json.loads(z.read('FlyingProbeTesting.json'))['pins']['rows']
   nets=defaultdict(set);rev=defaultdict(set);seen=set()
   for t in pins:
    key=t[1].replace('_','.')
    if key not in pads: raise ValueError('unexpected probe '+key)
    assert dist(pads[key]['p'],[a*.0254 for a in t[2:4]])<.003
    seen.add(key);nets[pads[key]['net']].add(t[6]);rev[t[6]].add(pads[key]['net'])
   assert seen==set(pads) and all(len(v)==1 for v in [*nets.values(),*rev.values()])
   r['probe']=dict(pins=len(seen),aliases={k:list(v)[0]for k,v in nets.items()if k not in v})
  save(root/(src.stem+'-cam.json'),r)
  print(name,r['islands'],r['shorts'],r['splits'],r['min_edge_mm'],r['min_clearance_mm'],r['probe'])
  require(r['covered'] and not r['shorts'] and not r['splits'] and r['islands']==data['summary']['netCount'],'check copper')
  return b
if __name__=='__main__':
 root=Path(sys.argv[1])
 a=calculate(root,'fabrication.zip')
 if len(sys.argv)>2:
  b=calculate(root,sys.argv[2])
  diff={str(k):{n:p.symmetric_difference(b.cu[k][n]).area for n,p in v.items()}for k,v in a.cu.items()}
  save(root/'copper-delta-mm2.json',diff)
  delta=sum(sum(x.values())for x in diff.values())
  print('total delta mm2',delta)
  require(delta==0,'copper differs, review before release')




