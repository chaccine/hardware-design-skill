"""Offline workflow for the supported EPRO2 subset. Writes only a fresh directory; no editor session."""
import sys,subprocess,os,shutil,argparse
from archive import Path,save,load,bridge,require
from isolate import verify
here=Path(__file__).resolve().parent
official=here.parent/'vendor/eprj3'
py=[sys.executable,'-B','-X','utf8']
def main():
    a=argparse.ArgumentParser(description=__doc__)
    a.add_argument('project',type=Path)
    a.add_argument('out',type=Path)
    a.add_argument('--gerber',type=Path)
    a.add_argument('--layout',type=Path,help='Path to lceda-layout-skill (required for the review pipeline)')
    args=a.parse_args()
    root=args.out.resolve()
    layouts=[args.layout] if args.layout else [
        here.parent.parent/'lceda-layout-skill',
        Path.home()/'.agents/skills/lceda-layout-skill',
        Path(os.environ.get('CODEX_HOME') or Path.home()/'.codex')/'skills/lceda-layout-skill']
    paths=['tools/epru_reader.py','tools/route_score.py','rules/lceda-rules.yaml']
    layout=next((x.resolve() for x in layouts if all((x/f).is_file() for f in paths)),None)
    if not layout: a.error('Missing lceda-layout-skill. See README.md or supply --layout PATH.')
    if args.gerber:
        import importlib.util
        if importlib.util.find_spec('shapely') is None:
            a.error('Gerber review requires Shapely. Run python -m pip install -r requirements.txt in a virtual environment.')
    require(shutil.which('node') and (official/'scripts/init.js').is_file(),'need Node and vendor/eprj3')
    subprocess.run([*py,here/'isolate.py',root,'--project',args.project]+(['--gerber',args.gerber] if args.gerber else []),check=True)
    status={}
    def call(name,cmd,stdout=False):
        cp=subprocess.run(cmd,capture_output=True,cwd=root,timeout=180)
        (root/(name+('.json' if stdout else '.log'))).write_bytes(cp.stdout)
        (root/(name+'.err')).write_bytes(cp.stderr)
        status[name]=cp.returncode
        save(root/'exit-codes.json',status)
        print(name,cp.returncode)
        if not stdout and cp.returncode:raise RuntimeError(name+' failed, check log')
    try:
        call('reader',[*py,layout/'tools/epru_reader.py','--input','baseline.epro2','--output','board.json'])
        call('score',[*py,layout/'tools/route_score.py','--board','board.json','--rules',layout/'rules/lceda-rules.yaml','--output','route-score.json'])
        bridge(root,official)
        for name in ('netlist','pcb','validate','padcheck','erc','drc'):
            tool='netlist' if name=='pcb' else name
            flags={'drc':['--routed'],'pcb':['--pcb']}.get(name,[])
            call(name,['node',official/'scripts'/(tool+'.js'),'--dir','candidate','--json',*flags],True)
        call('inspect',[*py,here/'inspect_board.py',root])
        call('render',[*py,here/'render.py',root])
        if args.gerber:call('copper',[*py,here/'copper.py',root])
    finally:verify(root)
    if any(status.values()):print('Findings or failed tools. Review JSON and stderr.');sys.exit(2)
if __name__=='__main__': main()
