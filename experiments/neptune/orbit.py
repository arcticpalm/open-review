"""2010 WD81. Run alongside the frozen JPL files. Units AU, days, solar masses."""
import argparse,json
from pathlib import Path
import numpy as np
import rebound

GM=132712440041.279419
G=GM*86400**2/149597870.7**3
m=np.array([GM+22031.868551+324858.592+398600.435507+4902.800118+42828.375816,
        126712764.100000,37940584.841800,5794556.4,6836527.100580])/GM
epoch=2456341.5
def vector(name):
    s=Path(f'vectors{name}.txt').read_text().split('$$SOE')[1].strip().splitlines()[0].split(',')
    assert float(s[0])==epoch
    return np.array(s[2:8],float)
def xyz(state):
    return dict(zip(['x','y','z','vx','vy','vz'],state))
def build(ids):
    giants=np.array([vector(i) for i in [5,6,7,8]])
    sim=rebound.Simulation()
    sim.G=G
    sim.add(m=m[0],**xyz(-m[1:]@giants/m[0]))
    for mi,r in zip(m[1:],giants):
        sim.add(m=mi,**xyz(r))
    sim.N_active=5
    sim.testparticle_type=0
    c=json.loads(Path('jpl.json').read_text())['orbit']['covariance']
    assert c['labels']==['e','q','tp','node','peri','i'] and float(c['epoch'])==epoch
    center=np.array([x['value'] for x in c['elements']],float)
    L=np.linalg.cholesky(np.array(c['data'],float))
    sun=rebound.Particle(m=1,**xyz(vector('10')))
    for j,idx in enumerate([0]+ids):
        e,q,tp,node,peri,inc=center if idx<=0 else center + L @ np.random.default_rng(810000+idx).normal(size=6)
        a=q/(1-e)
        p=rebound.Particle(simulation=sim,primary=sun,a=a,e=e,inc=np.radians(inc),
            Omega=np.radians(node),omega=np.radians(peri),M=(epoch-tp)*np.sqrt(G/a**3))
        if idx==0:
            delta=np.abs(np.r_[p.xyz,p.vxyz]-vector('DES'))
            assert delta[:3].max()<1e-7 and delta[3:].max()<1e-10, delta
        if idx<0: # artificial comparison orbit
            ref=sim.com()
            o=p.orbit(primary=ref,G=G)
            p=rebound.Particle(simulation=sim,primary=ref,a=64.,e=o.e,inc=o.inc,
                                Omega=o.Omega,omega=o.omega,M=o.M)
        if j:
            sim.add(p)
    return sim
def run(ids,years,dt,cadence,out):
    assert (cadence/dt).is_integer() and years%cadence==0
    sim=build(ids)
    sim.integrator='whfast'
    sim.dt=dt*365.25
    sim.ri_whfast.safe_mode=0
    sim.ri_whfast.keep_unsynchronized=1
    ts=np.arange(0,years+1,cadence)
    data=np.empty((len(ts),len(ids),4))
    ps=sim.particles
    for n,year in enumerate(ts):
        if n:
            sim.steps(int(cadence/dt))
            sim.synchronize()
        ref=sim.com()
        nep=ps[4].orbit(primary=ref)
        for k,idx in enumerate(ids):
            o=ps[5+k].orbit(primary=ref)
            angle=np.degrees(3*o.l-nep.l-2*o.pomega)%360
            data[n,k]=angle,o.a,o.e,np.degrees(o.inc)
    assert abs(sim.t/365.25-years)<.001
    np.savez(out,ids=ids,years=ts,data=data,step=dt)
    for idx,x in zip(ids,data.transpose(1,0,2)):
        print(idx, 'a0, phi0, min, max, unwrapped span', *(round(v,4) for v in [
            x[0,1],x[0,0],x[:,0].min(),x[:,0].max(),np.ptp(np.unwrap(x[:,0],period=360))]))
if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('out')
    p.add_argument('ids',nargs='+',type=int)
    p.add_argument('--years',type=int,default=10000000)
    p.add_argument('--step',type=float,default=.5)
    p.add_argument('--sample',type=int,default=500)
    args=p.parse_args()
    run(args.ids,args.years,args.step,args.sample,args.out)
