"""Render local-only inspection views. Never execute content from a design archive."""
from archive import *
import sys,base64
root=Path(sys.argv[1])
d=load(root/'review-data.json')
with zipfile.ZipFile(root/'baseline.epro2') as z:
    for key in ['SCH_PAGE','PCB']:
        uid=extract(root/'baseline.epro2')[key][0][0][1]['uuid']
        path='IMAGE/'+uid+'.webp'
        if path in z.namelist(): d[key]=base64.b64encode(z.read(path)).decode()
text=Path(__file__).with_name('review.html').read_text('utf-8')
(root/'review.html').write_text(text.replace('/*DATA*/',json.dumps(d,ensure_ascii=False).replace('<','\\u003c')),'utf-8')
