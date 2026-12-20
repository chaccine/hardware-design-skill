"""Compare the CAM instruction stream for EasyEDA's G54D dialect, preserving polarity and selected aperture geometry."""
from archive import save,Path,zipfile,require
import re,sys
def normalize(n,raw):
    if n.lower().endswith(('.json','.txt')):return raw
    defs={};out=[]
    for line in raw.splitlines():
        if n.endswith('.DRL'):
            if not line.startswith(b';'):out.append(line)
            continue
        if line.startswith(b'G04'):continue
        if line.startswith(b'%ADD'):
            k,v=re.fullmatch(rb'%ADD([0-9]+)(.*)',line).groups()
            require(k not in defs,'duplicate aperture')
            defs[k]=v
            continue
        if line.startswith(b'G54D'):
            line=b'SELECT '+defs[line[4:-1]]
        elif re.fullmatch(rb'D[1-9][0-9]+\*',line):
            raise ValueError('unsupported selection syntax')
        out.append(line)
    return out
def compare(root):
    with zipfile.ZipFile(root/'fabrication.zip') as z,zipfile.ZipFile(root/'client.zip') as w:
        require(len(set(z.namelist()))==len(z.namelist()) and len(set(w.namelist()))==len(w.namelist()),'duplicate ZIP entries')
        same={n:(n in z.namelist() and n in w.namelist() and normalize(n,z.read(n))==normalize(n,w.read(n))) for n in sorted(set(z.namelist()+w.namelist()))}
        save(root/'cam-commands.json',same)
        print('matched',sum(same.values()),'of',len(same))
        require(same and all(same.values()),'CAM difference, inspect cam-commands.json')
if __name__=='__main__':compare(Path(sys.argv[1]))
