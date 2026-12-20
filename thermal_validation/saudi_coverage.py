"""Clear Landsat passes (scene cloud under 20%) and ECOSTRESS nights a month at Saudi coastal plants. Catalogs only, no images."""
import pystac_client,pandas as pd,numpy as np
from concurrent.futures import ThreadPoolExecutor
from thermal_validation.imagery import STAC
from thermal_validation import ecostress as eco
from thermal_validation.ecostress_score import sun_elevation
S={'Shoaiba':(20.63,39.56),'Rabigh':(22.66,39.035),'Jeddah South':(21.21,39.177),'Shuqaiq':(17.65,42.08),'Yanbu 3 / Yanbu 2':(23.88,38.35),'Yanbu 1':(23.974,38.214),'Jazan IGCC':(17.276,42.362),'Ghazlan':(26.854,49.899),'Qurayyah':(25.85,50.12),'Jubail':(26.90,49.77),'Ras Al-Khair':(27.533,49.14)}
cl=pystac_client.Client.open(STAC);R=[]
for k,(la,lo) in S.items():
    it=[i for i in cl.search(collections=['landsat-c2-l2'],intersects={'type':'Point','coordinates':[lo,la]},datetime='2019-01-01/2026-09-30',query={'platform':{'in':['landsat-8','landsat-9']}}).items() if i.properties['landsat:collection_category']=='T1']
    s=pd.DataFrame({'t':[pd.Timestamp(i.datetime).tz_convert(None) for i in it],'c':[i.properties['eo:cloud_cover'] for i in it],'p':[i.properties['landsat:wrs_path'] for i in it]});s['d']=s.t.dt.date;s=s.sort_values('c').drop_duplicates(['p','d']);s=s[s.c<20]
    n=s.groupby(s.t.dt.to_period('M')).size().reindex(pd.period_range('2019-01','2026-09',freq='M'),fill_value=0);o,w=n[:'2021-12'],n['2022-01':]
    su=w[w.index.month.isin([6,7,8,9])]
    row=dict(site=k,paths=s.p.nunique(),m1921=o.mean(),m2226=w.mean(),summer2226=su.mean(),none1921=(o==0).mean(),none2226=(w==0).mean())
    try:
        P=[]
        for a,b in(('2019-01-01','2022-12-31'),('2023-01-01','2026-09-30')):
            eco.PERIOD=f'{a}T00:00:00Z,{b}T23:59:59Z';d=eco.latest(eco.granules(lo,la));t=pd.to_datetime(d.t,utc=True);d=d[[sun_elevation(x,lo,la)<0 for x in t]].drop_duplicates('orbit');P.append(len(d)/(48 if a<'2020' else 45))
        row.update(eco1922=P[0],eco2326=P[1])
    except Exception as e:row['eco1922']=type(e).__name__
    R.append(row)
print(pd.DataFrame(R).round(2).to_string(index=False))
