"""Saudi crude-burn benchmark: temperature and season only. Uses JODI 2009-2022 (KAPSARC copy); later months are never requested."""
# Benchmark on 2009-2022 only. 2023 on is not requested.
import requests,pandas as pd,numpy as np,io
B='https://datasource.kapsarc.org/api/explore/v2.1/catalog/datasets/saudi-oil-database/exports/json'
def get(flow,prod):
    r=requests.get(B,params={'where':f"flow_breakdown='{flow}' and energy_product='{prod}' and unit_of_measure='Thousand Barrels per day (kb/d)' and time_period<date'2023-01-01'",'select':'time_period,value,assessment_code'},timeout=90)
    d=pd.DataFrame(r.json());d['m']=pd.PeriodIndex(pd.to_datetime(d.time_period),freq='M');return d.set_index('m').sort_index()
c=get('Direct use','Crude oil');f=get('Demand','Fuel oil')
for n,d in(('crude',c),('fueloil',f)):
    v=d.value;print(n,len(d),d.index.min(),d.index.max(),'first nonzero',v[v>0].index.min(),'missing 2009+',int((v['2009-01':].isna()|(v['2009-01':]==0)).sum()),d['2009-01':].assessment_code.value_counts().to_dict())
# daily temperature, 5 cities weighted by rough 2022 census population of their regions
W={'riyadh':(24.71,46.68,8.6),'jeddah':(21.5,39.2,8.0),'dammam':(26.4,50.0,5.1),'madinah':(24.47,39.6,2.1),'abha_jazan':(17.3,42.6,3.4)}
T=0;tot=sum(w for *_,w in W.values())
for k,(la,lo,w) in W.items():
    r=requests.get('https://power.larc.nasa.gov/api/temporal/daily/point',params=dict(parameters='T2M',community='RE',latitude=la,longitude=lo,start='20090101',end='20221231',format='JSON'),timeout=200).json()
    s=pd.Series(r['properties']['parameter']['T2M']);s.index=pd.to_datetime(s.index);T=T+w/tot*(s-22).clip(lower=0)
cdd=T.resample('MS').mean();cdd.index=cdd.index.to_period('M')
D=pd.DataFrame({'crude':c.value,'fo':f.value,'cdd':cdd}).loc['2009-01':'2022-12'].dropna();D['sum']=D.crude+D.fo
print(len(D));mon=pd.get_dummies(D.index.month,dtype=float).set_index(D.index)
def r2(y,X):
    X=np.column_stack([np.ones(len(y)),X]);e=y-X@np.linalg.lstsq(X,y,rcond=None)[0];return 1-(e**2).sum()/((y-y.mean())**2).sum()
def oos(y,mk,start=2014):
    e,n=[],[]
    for yr in range(start,2023):
        tr,te=y.index.year<yr,y.index.year==yr;A=mk();A=np.column_stack([np.ones(len(y)),A]);b=np.linalg.lstsq(A[tr],y[tr],rcond=None)[0];e+=list(y[te]-A[te]@b);n+=list(y[te]-y[tr].mean())
    return 1-np.sum(np.square(e))/np.sum(np.square(n)),np.sqrt(np.mean(np.square(e)))
for k in('crude','fo','sum'):
    y=D[k];dy=y.diff(12).dropna();dx=D.cdd.diff(12).loc[dy.index];yr=pd.get_dummies(D.index.year,dtype=float).set_index(D.index)
    print(k,'mean',round(y.mean()),'| in-sample R2 CDD',round(r2(y,D[['cdd']].values),2),'| + year level',round(r2(y,np.column_stack([D.cdd,yr.iloc[:,1:]])),2),'| months only',round(r2(y,mon.iloc[:,1:].values),2),'| yoy change on yoy CDD',round(r2(dy,dx.values[:,None]),2))
    o=oos(y,lambda:D[['cdd']].values);print('   out of sample: CDD fit on past years R2 %.2f rmse %.0f'%o,end='')
    last=y.shift(12).loc['2014':];g=y.loc['2014':];e=g-last;print(' | same month last year rmse %.0f'%np.sqrt((e**2).mean()),end='')
    # last year's value + CDD change; and level from latest published (2-month lag) anomaly
    X=lambda:np.column_stack([D.cdd,y.shift(2).bfill(),D.cdd.shift(2).bfill()]);o=oos(y,X);print(' | CDD + value 2 months back R2 %.2f rmse %.0f'%o)
print('\n--- recursive, test 2014-2022 and 2019-2022')
y=D.crude;M=mon.iloc[:,1:].values
specs={'cdd':[D.cdd],'months':[],'months+cdd':[D.cdd],'months+cdd+lag2':[D.cdd,y.shift(2),D.cdd.shift(2)],'months+cdd+lag1 (eve of release)':[D.cdd,y.shift(1),D.cdd.shift(1)],'same, fuel oil lag1 too':[D.cdd,y.shift(1),D.cdd.shift(1),D.fo.shift(1)]}
for n,v in specs.items():
    X=np.column_stack([np.ones(len(y))]+([M] if 'months' in n or 'same' in n else [])+[x.bfill().values for x in v]);P=pd.Series(np.nan,y.index)
    for t in range(60,len(y)):P.iloc[t]=X[t]@np.linalg.lstsq(X[:t-1],y.values[:t-1],rcond=None)[0]
    for a in('2014','2019'):
        e=(y-P)[a:];print(f'{n:36s}{a} rmse {np.sqrt((e**2).mean()):.0f}  R2 {1-(e**2).sum()/((y[a:]-y[a:].mean())**2).sum():.2f}',end=' | ')
    print()
s=y['2014':];print('sd of crude 2014+ %.0f, 2019+ %.0f; month to month change sd %.0f'%(s.std(),y['2019':].std(),y.diff()['2014':].std()))
