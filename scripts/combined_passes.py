"""Exploratory, metadata only: clear Landsat + ECOSTRESS passes. Run alt_thermal_granules.py first."""
import requests,pandas as pd,numpy as np,time,os
g=pd.read_csv('data/china/plants_1gw.csv');g=g[g.w2>=.5];s=g.sample(12,random_state=0).reset_index(drop=True)
T0,T1='2023-01-01','2025-12-31'
# landsat
L=[]
for i,p in s.iterrows():
    for k in range(4):
        r=requests.post('https://planetarycomputer.microsoft.com/api/stac/v1/search',json={"collections":["landsat-c2-l2"],"datetime":"2018-01-01/2026-11-30","intersects":{"type":"Point","coordinates":[p.lon,p.lat]},"limit":1000},timeout=90)
        if r.ok:break
        time.sleep(3)
    for z in r.json()['features']:
        q=z['properties'];L.append((i,q['platform'],q['datetime'],q['eo:cloud_cover'],q['view:sun_elevation']))
L=pd.DataFrame(L,columns=['n','sat','t','cc','sun']);L['t']=pd.to_datetime(L.t,utc=True,format='ISO8601');L['day']=L.t.dt.date
print(L.drop_duplicates(['n','sat','day']).groupby(['sat',L.t.dt.year]).size().unstack().div(144).round(1).to_string())
L=L.sort_values('cc').drop_duplicates(['n','day']);L=L[L.sat.isin(['landsat-8','landsat-9'])]
# weather
W={}
for i,p in s.iterrows():
    for k in range(5):
        r=requests.get('https://archive-api.open-meteo.com/v1/archive',params={'latitude':p.lat,'longitude':p.lon,'start_date':T0,'end_date':'2026-11-30','hourly':'cloud_cover,cloud_cover_low,cloud_cover_mid,cloud_cover_high','timezone':'GMT'},timeout=120)
        if r.ok:break
        print(r.status_code,r.text[:100]);time.sleep(15)
    h=r.json()['hourly'];W[i]=pd.DataFrame(h).assign(time=lambda d:pd.to_datetime(d.time,utc=True)).set_index('time')
pd.concat(W).to_csv('data/china/cloud_hourly.csv')
def at(d):
    return [W[n].cloud_cover.get(t.round('h'),np.nan) for n,t in zip(d.n,d.t)]
L=L[L.t>='2023-01-01'].copy();L['era']=at(L);L['clear']=L.cc<20
print('Landsat clear',round(L.clear.mean(),3)); 
thr=min(range(1,101),key=lambda x:abs((L.era<x).mean()-L.clear.mean()));print('thr',thr,'agreement',round(((L.era<thr)==L.clear).mean(),2),'hit',round((L.era<thr)[L.clear].mean(),2))
bins=[-1,5,20,40,60,80,95,100];L['b']=pd.cut(L.era,bins);pc=L.groupby('b').clear.mean();print(pc.round(2).to_dict())
d=pd.read_csv('data/china/alt_thermal_granules.csv');d['t']=pd.to_datetime(d.t,utc=True,format='ISO8601')
e=d[(d['prod']=='ECO_L2T_LSTE')&(d.ver==2)&(d.t>='2023')&(d.t<'2026-12')].copy();e['m']=e.t.dt.floor('5min');e=e.drop_duplicates(['n','m'])
e['era']=at(e);e['pc']=pd.cut(e.era,bins).map(pc).astype(float)
lh=(e.t+pd.Timedelta(hours=8)).dt.hour;print('local CST hour',np.histogram(lh,[0,6,9,12,15,18,24])[0]/len(e))
print('era<thr share eco',round((e.era<thr).mean(),3),'binned',round(e.pc.mean(),3),'day',round(e.pc[(lh>=8)&(lh<17)].mean(),3),'night',round(e.pc[(lh<6)|(lh>=19)].mean(),3))
mon=47;o=s[['plant','prov']].copy();o['plant']=o.plant.str.replace(' Power Station','')
o['L_pass']=L.groupby('n').size()/mon;o['L_clear']=L.groupby('n').clear.sum()/mon
o['E_pass']=e.groupby('n').size()/mon;o['E_clear']=e.groupby('n').pc.sum()/mon
o['comb_hi']=o.L_clear+o.E_clear;o['comb_lo']=o.L_clear+.78*o.E_clear
# share of plant-months reaching 3 (expected, poisson-binomial by simulation)
rng=np.random.default_rng(0);L['ym']=L.t.dt.strftime('%Y-%m');e['ym']=e.t.dt.strftime('%Y-%m');idx=pd.MultiIndex.from_product([range(12),sorted(L.ym.unique())],names=['n','ym'])
lc=L.groupby(['n','ym']).clear.sum().reindex(idx,fill_value=0);R=[];R1=[]
for _ in range(200):
    x=e.assign(c=rng.random(len(e))<e.pc*.89).groupby(['n','ym']).c.sum().reindex(idx,fill_value=0);R.append(lc+x)
R=np.array(R)
for nm,A in (('landsat',lc.to_numpy()[None]),('combined',R)): print(nm,'mean',A.mean().round(2),'median',np.median(A),'share >=3',(A>=3).mean().round(2),'share>=4',(A>=4).mean().round(2),'share 0',(A==0).mean().round(2))
o['share3']=[(R[:,idx.get_level_values(0)==n]>=3).mean() for n in range(12)]
print(o.round(2).to_string());print(o.select_dtypes('number').median().round(2).to_dict(),o.select_dtypes('number').mean().round(2).to_dict())
o.to_csv('data/china/combined_passes.csv',index=False)
# night Landsat in USGS STAC
for i in (0,9,10):
    p=s.loc[i]
    r=requests.post('https://landsatlook.usgs.gov/stac-server/search',json={"collections":["landsat-c2l1"],"intersects":{"type":"Point","coordinates":[p.lon,p.lat]},"datetime":"2023-01-01T00:00:00Z/2026-11-30T00:00:00Z","limit":10,"query":{"view:sun_elevation":{"lt":0}}},timeout=90)
    print(r.status_code,[ (f['id'],f['properties'].get('view:sun_elevation')) for f in r.json().get('features',[])][:10] if r.ok else r.text[:200], r.json().get('context') or r.json().get('numberMatched') if r.ok else '')
