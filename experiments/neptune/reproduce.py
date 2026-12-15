"""Offline rerun from included snapshot. Outputs go to a user-selected folder."""
import sys
from pathlib import Path
from orbit import *
from hashlib import sha256
from concurrent.futures import ProcessPoolExecutor

jobs=[
 ('main', [0,*range(1,17)],10_000_000,.5,500),
 ('second', list(range(17,33)),10_000_000,.5,500),
 ('half',[0,1,2,3,4],10_000_000,.25,100),
 ('fine1',list(range(5,16)),10_000_000,.25,500),
 ('check16',[16,28,32],10_000_000,.25,100),
 ('fine2',[*range(17,28),29,30,31],10_000_000,.25,500),
 ('eighth',[16,28,32,0],10_000_000,.125,250),
 ('demo',[0,-1,1,2],100_000,.5,100),
 ('long',[0,32,28,16],100_000_000,.5,500)]
def crosscheck(path):
    s=build([0])
    s.integrator='ias15'
    ps=s.particles
    data=[]
    for year in range(0,100001,100):
        s.integrate(year*365.25)
        ref=s.com()
        o=ps[5].orbit(primary=ref)
        n=ps[4].orbit(primary=ref)
        data.append(np.degrees(3*o.l-n.l-2*o.pomega)%360)
    np.savetxt(path/'ias.txt',data)
def summarize(path):
    rows=['run,orbit,step_yr,sample_yr,duration_yr,a0_au,phi_min_deg,phi_max_deg,unwrapped_span_deg,passes_screen']
    for name,ids,years,dt,stride in jobs:
        if not (path/(name+'.npz')).exists(): continue
        with np.load(path/(name+'.npz')) as data:
            assert data['ids'].tolist()==ids and dt==data['step']
            assert np.array_equal(data['years'],np.arange(0,years+1,stride))
            for idx,x in zip(ids,data['data'].transpose(1,0,2)):
                a=x[:,0]
                angle=np.unwrap(a,period=360)
                assert np.all(np.isfinite(x))
                # Require repeated reversals of appreciable size (ignore short wiggles).
                middle=(min(angle)+max(angle))/2
                sides=np.sign((angle-middle)[abs(angle-middle)>20])
                passes=np.ptp(angle)<360 and np.count_nonzero(np.diff(sides))>=4
                rows.append(f'{name},{idx},{dt},{stride},{years},{x[0,1]:.7f},{a.min():.4f},{a.max():.4f},{np.ptp(angle):.4f},{passes}')
    (path/'results.csv').write_text('\n'.join(rows)+'\n')
    demo=np.load(path/'demo.npz')['data'][:,0,0]
    print('Max absolute IAS15 vs WHFast angle difference in degrees',max(abs(demo-np.loadtxt(path/'ias.txt'))))
if __name__=='__main__':
    for line in Path('SHA256SUMS').read_text().splitlines():
        digest,f=line.split()
        assert sha256(Path(f).read_bytes()).hexdigest()==digest
    out=Path(sys.argv[1] if len(sys.argv)>1 else 'rerun')
    out.mkdir(exist_ok=True)
    quick='--quick' in sys.argv
    with ProcessPoolExecutor(max_workers=3) as pool:
        tasks=[pool.submit(run,ids,years,dt,stride,out/name) for name,ids,years,dt,stride in jobs if not quick or name=='demo']
        crosscheck(out)
        for task in tasks: task.result()
    summarize(out)
