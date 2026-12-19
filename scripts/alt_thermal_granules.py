"""Exploratory, metadata only: ECOSTRESS and ASTER passes over the 12 sampled plants (NASA CMR)."""
import requests,json,pandas as pd,time
B='https://cmr.earthdata.nasa.gov/search/granules.umm_json'
g=pd.read_csv('data/china/plants_1gw.csv');g=g[g.w2>=.5];s=g.sample(12,random_state=0).reset_index(drop=True)
def q(sn,ver,lon,lat,t):
    out=[];h={}
    while True:
        for k in range(5):
            r=requests.get(B,params={'short_name':sn,**({'version':ver} if ver else {}),'point':f'{lon},{lat}','temporal':t,'page_size':2000},headers=h,timeout=120)
            if r.ok: break
            time.sleep(3)
        j=r.json()['items'];out+=j
        if 'CMR-Search-After' not in r.headers or not j: return out
        h={'CMR-Search-After':r.headers['CMR-Search-After']}
rows=[];first=True
for i,p in s.iterrows():
    for sn,v in (('ECO_L2T_LSTE','002'),('ECO_L2T_LSTE','003'),('ECO_L2_LSTE','002'),('AST_L1T','004')):
        it=q(sn,v,p.lon,p.lat,'2018-07-01T00:00:00Z,2026-12-19T00:00:00Z')
        if i==0 and it:
            u=it[0]['umm'];print(sn,v,json.dumps(u['SpatialExtent'])[:700],u.get('CloudCover'),[ (a['Name'],a['Values'][:1]) for a in u.get('AdditionalAttributes',[])][:40])
        for z in it:
            u=z['umm'];t=u['TemporalExtent'];t=t.get('RangeDateTime',{}).get('BeginningDateTime') or t.get('SingleDateTime')
            rows.append((i,sn,v,u['GranuleUR'],t,[d['Date'] for d in u.get('ProviderDates',[]) if d['Type']=='Insert'][:1],u.get('CloudCover')))
d=pd.DataFrame(rows,columns=['n','prod','ver','ur','t','ins','cloud']);d['t']=pd.to_datetime(d.t,utc=True,format='ISO8601');d['ins']=pd.to_datetime(d.ins.str[0],utc=True,format='ISO8601')
d.to_csv('data/china/alt_thermal_granules.csv',index=False)
d['min']=d.t.dt.floor('5min');u=d.drop_duplicates(['n','prod','ver','min'])
print(u.groupby(['prod','ver',u.t.dt.year]).size().unstack().div(12*12).round(1).to_string())
print(u.groupby(['prod','ver']).t.agg(['min','max']).to_string())
e=u[(u['prod']=='ECO_L2T_LSTE')&(u.ver=='002')]
print(e[e.t>='2026'].groupby([e.n,e.t.dt.month]).size().unstack().fillna(0).astype(int).to_string())
r=u[u.t>='2026-03'];lag=(r.ins-r.t).dt.total_seconds()/86400;print(lag.groupby([r['prod'],r.ver]).describe(percentiles=[.5,.9]).round(1).to_string())
