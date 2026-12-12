import pandas as pd, numpy as np, sys, os, re
from sklearn.ensemble import HistGradientBoostingClassifier
from sklearn.metrics import roc_auc_score, average_precision_score
from sklearn.model_selection import GroupShuffleSplit
import statsmodels.formula.api as smf
d=sys.argv[1]; r=lambda f: pd.read_csv(os.path.join(d,f),low_memory=False)
st=r('edstays.csv.gz'); st['intime']=pd.to_datetime(st.intime); st['outtime']=pd.to_datetime(st.outtime)
tr=r('triage.csv.gz'); mr=r('medrecon.csv.gz',); px=r('pyxis.csv.gz'); dg=r('diagnosis.csv.gz')
def rg(x):
    x=x.upper()
    for k,v in [('BLACK','Black'),('WHITE','White'),('HISPANIC','Hisp'),('LATINO','Hisp'),('ASIAN','Asian'),('UNKNOWN','Unk'),('DECLINED','Unk'),('UNABLE','Unk')]:
        if k in x: return v
    return 'Other'
st['race_g']=st.race.map(rg)
df=st.merge(tr,on=['subject_id','stay_id'])
rng={'temperature':(90,110),'heartrate':(20,250),'resprate':(4,60),'o2sat':(50,100),'sbp':(50,300),'dbp':(20,200)}
for c,(a,b) in rng.items(): df.loc[~df[c].between(a,b),c]=np.nan
df['pain_n']=pd.to_numeric(df.pain,errors='coerce'); df.loc[~df.pain_n.between(0,10),'pain_n']=np.nan
df['si']=df.heartrate/df.sbp
df['hour']=df.intime.dt.hour; df['male']=(df.gender=='M').astype(int)
df['amb']=df.arrival_transport.isin(['AMBULANCE','HELICOPTER']).astype(int)
mrb=mr.groupby('stay_id').agg(nmed=('name','nunique'),
   benzo=('etcdescription',lambda s: s.fillna('').str.contains('Benzodiazepine').any()),
   opi_home=('etcdescription',lambda s: s.fillna('').str.contains('Opioid').any()),
   anticoag=('etcdescription',lambda s: s.fillna('').str.contains('Anticoagulant').any()),
   insulin=('etcdescription',lambda s: s.fillna('').str.contains('Insulin').any()))
df=df.merge(mrb,left_on='stay_id',right_index=True,how='left')
df['medrec']=df.nmed.notna().astype(int)
for c in ['nmed','benzo','opi_home','anticoag','insulin']: df[c]=df[c].fillna(0).astype(float)
df=df.sort_values(['subject_id','intime']).reset_index(drop=True)
# prior utilisation within 365d (per-patient shift preserves intervals)
def prior(g):
    t=g.intime.values.astype('datetime64[s]').astype(np.int64); a=(g.disposition=='ADMITTED').values.astype(int)
    n=np.zeros(len(t)); na=np.zeros(len(t)); j=0
    for i in range(len(t)):
        while t[j]<t[i]-365*86400: j+=1
        n[i]=i-j; na[i]=a[j:i].sum()
    return pd.DataFrame({'prior_n':n,'prior_adm':na},index=g.index)
pr=df.groupby('subject_id',group_keys=False)[['intime','disposition']].apply(prior)
df=df.join(pr)
df['next_in']=df.groupby('subject_id').intime.shift(-1)
gap=(df.next_in-df.outtime).dt.total_seconds()/3600
df['ret72']=(gap<=72).astype(int)
df['admit']=(df.disposition=='ADMITTED').astype(int)
cc=df.chiefcomplaint.fillna('').str.upper()
toks=cc.str.split(',').explode().str.strip()
top=toks.value_counts().head(80).index
for i,t in enumerate(top): df[f'cc{i}']=cc.str.contains(re.escape(t)).astype(np.int8)
ccf=[f'cc{i}' for i in range(len(top))]
base=['acuity']
vit=['temperature','heartrate','resprate','o2sat','sbp','dbp','pain_n','si']
ctx=['male','amb','hour','nmed','medrec','benzo','opi_home','anticoag','insulin','prior_n','prior_adm']
gss=GroupShuffleSplit(1,test_size=0.25,random_state=0); tri,tei=next(gss.split(df,groups=df.subject_id))
def run(name,mask,y,sets):
    D=df[mask]; tr_=D.index.intersection(df.index[tri]); te_=D.index.intersection(df.index[tei])
    print(f"== {name}: n={mask.sum()} prev={df.loc[mask,y].mean():.3f}")
    for lab,f in sets:
        m=HistGradientBoostingClassifier(max_iter=300,learning_rate=0.08,random_state=0).fit(df.loc[tr_,f],df.loc[tr_,y])
        p=m.predict_proba(df.loc[te_,f])[:,1]
        print(f"  {lab:35s} AUROC={roc_auc_score(df.loc[te_,y],p):.3f} AUPRC={average_precision_score(df.loc[te_,y],p):.3f}")
    return m,te_,p
allm=np.ones(len(df),bool)
nomed=['male','amb','hour','prior_n','prior_adm']
run('Yatış, ilaç listesi olmadan',allm,'admit',[('ESI+vitaller+geçmiş+şikâyet',base+vit+nomed+ccf),('vitaller+geçmiş+şikâyet (ESI yok)',vit+nomed+ccf)])
home=(df.disposition=='HOME').values
m,te_,p=run('72s dönüş, ilaç listesi olmadan',home,'ret72',[('ESI+vit+geçmiş+şikâyet',base+vit+nomed+ccf)])
print("medrec rate by admit",df.groupby('admit').medrec.mean().round(3).to_dict())
