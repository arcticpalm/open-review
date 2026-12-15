import urllib.parse,subprocess,pathlib
for key in ('10','5','6','7','8','DES=2010 WD81;'):
    opts=dict(COMMAND=key,CENTER='500@0',EPHEM_TYPE='VECTORS',TLIST='2456341.5',REF_PLANE='ECLIPTIC',OUT_UNITS='AU-D',VEC_TABLE='2',CSV_FORMAT='YES',VEC_CORR='NONE')
    url='https://ssd.jpl.nasa.gov/api/horizons.api?format=text&'+urllib.parse.urlencode({k:"'"+v+"'" for k,v in opts.items()})
    p=pathlib.Path('vectors'+key.split('=')[0]+'.txt')
    if not p.exists() or '$$SOE' not in p.read_text():
        subprocess.run(['curl','--retry','2','--max-time','15','-fsSL',url,'-o',str(p)],check=True)
    a=p.read_text()
    print(key, a.split('$$SOE')[-1][:160],flush=True)
