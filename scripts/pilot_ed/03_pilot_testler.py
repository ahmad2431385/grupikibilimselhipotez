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
run('Yatış (ADMITTED)',allm,'admit',[('ESI tek başına',base),('ESI+vitaller',base+vit),('ESI+vitaller+bağlam',base+vit+ctx),('ESI+vitaller+bağlam+şikâyet',base+vit+ctx+ccf)])
# ESI3 undertriage subset
e3=(df.acuity==3).values
run('Yatış, yalnız ESI 3',e3,'admit',[('vitaller',vit),('vitaller+bağlam+şikâyet',vit+ctx+ccf)])
print("ESI3 admit by SI>=1:",df[e3].groupby(df[e3].si>=1).admit.mean().round(3).to_dict())
home=(df.disposition=='HOME').values
m,te_,p=run('72 saat dönüş (eve taburcu)',home,'ret72',[('ESI+vitaller',base+vit),('+bağlam+şikâyet',base+vit+ctx+ccf)])
q=pd.qcut(p,10,labels=False); yy=df.loc[te_,'ret72'].values
print("  ret72 top decile rate",yy[q==9].mean().round(3),"bottom",yy[q==0].mean().round(3))
# frequent use: >=4 visits in next 365d after a visit (index: random visit = first per patient)
df['n_next365']=0
fst=df.groupby('subject_id').head(1).index
t=df.groupby('subject_id').intime.transform('first'); within=(df.intime>t)&(df.intime<=t+pd.Timedelta(days=365))
cnt=within.groupby(df.subject_id).sum()
df.loc[fst,'n_next365']=df.loc[fst,'subject_id'].map(cnt).values
df['freq']=(df.n_next365>=4).astype(int)
fm=np.zeros(len(df),bool); fm[fst]=True
run('Sık başvuru (ilk ziyaretten sonra 1 yılda ≥4)',fm,'freq',[('ESI+vitaller',base+vit),('+bağlam+şikâyet',base+vit+ctx+ccf)])
# equity: opioid among pain>=7
op=px.name.str.upper().str.contains('MORPHINE|HYDROMORPHONE|OXYCODONE|FENTANYL|HYDROCODONE|TRAMADOL|CODEINE|METHADONE|MEPERIDINE')
ops=set(px.loc[op,'stay_id']); df['opioid']=df.stay_id.isin(ops).astype(int)
nsa=set(px.loc[px.name.str.upper().str.contains('IBUPROFEN|KETOROLAC|NAPROXEN|ACETAMINOPHEN'),'stay_id'])
p1=dg[dg.seq_num==1][['stay_id','icd_code','icd_version']]
p1['grp']=np.where(p1.icd_code.str[:1].isin(['M'])|((p1.icd_version==9)&p1.icd_code.str[:3].str.isdigit()&p1.icd_code.str[:3].apply(lambda x: x.isdigit() and 710<=int(x)<=739)),'MSK',
          np.where(p1.icd_code.str.startswith(('R10','789')),'ABD',np.where(p1.icd_code.str.startswith(('S','T','8','9')),'INJ','OTHER')))
df=df.merge(p1[['stay_id','grp']],on='stay_id',how='left'); df['grp']=df.grp.fillna('OTHER')
E=df[(df.pain_n>=7)&df.race_g.isin(['White','Black','Hisp','Asian'])&df.acuity.notna()].copy()
E['acuity']=E.acuity.astype(int).astype(str)
print("== Eşitlik: ağrı>=7 n=",len(E)," opioid oranı ırka göre",E.groupby('race_g').opioid.mean().round(3).to_dict())
mod=smf.logit("opioid ~ C(race_g, Treatment('White')) + male + C(acuity) + pain_n + C(grp) + np.log1p(nmed) + opi_home + amb",E).fit(disp=0)
ci=np.exp(mod.conf_int()); print((pd.DataFrame({'OR':np.exp(mod.params),'lo':ci[0],'hi':ci[1]}).round(3)).filter(like='race',axis=0).to_string())
print("  kadın/erkek opioid",E.groupby('male').opioid.mean().round(3).to_dict())
# ESI equity: undertriage = acuity 3-5 but admitted ... ESI given vitals
A=df[df.race_g.isin(['White','Black','Hisp','Asian'])].dropna(subset=['acuity','heartrate','sbp','o2sat','resprate','temperature']).copy()
A['high']=(A.acuity<=2).astype(int)
mod2=smf.logit("high ~ C(race_g, Treatment('White')) + male + heartrate + sbp + o2sat + resprate + temperature + pain_n + amb + np.log1p(nmed) + "+"+".join(ccf[:40]),A.dropna(subset=['pain_n'])).fit(disp=0,maxiter=200)
ci=np.exp(mod2.conf_int()); print("== ESI 1-2 alma OR (vitaller+şikâyet ayarlı)"); print(pd.DataFrame({'OR':np.exp(mod2.params),'lo':ci[0],'hi':ci[1]}).round(3).loc[lambda x: x.index.str.contains('race|male')].to_string())
# benzo & fall
B=df[df.medrec==1].copy(); B['fall']=B.chiefcomplaint.fillna('').str.upper().str.contains('FALL').astype(int)
print("== Benzo-düşme: n",len(B),"fall rate",B.groupby('benzo').fall.mean().round(3).to_dict())
mod3=smf.logit("fall ~ benzo + np.log1p(nmed) + male + C(race_g) + opi_home + anticoag",B).fit(disp=0)
print("  benzo OR",np.exp(mod3.params['benzo']).round(3),np.exp(mod3.conf_int().loc['benzo']).round(3).tolist())
print("== anticoag & fall -> admit among falls:",B[B.fall==1].groupby('anticoag').admit.mean().round(3).to_dict())
