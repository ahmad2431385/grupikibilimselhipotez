import pandas as pd, numpy as np, sys, os
d=sys.argv[1]
r=lambda f: pd.read_csv(os.path.join(d,f),low_memory=False)
pd.set_option('display.width',200)
st=r('edstays.csv.gz')
st['intime']=pd.to_datetime(st.intime); st['outtime']=pd.to_datetime(st.outtime)
st['los_h']=(st.outtime-st.intime).dt.total_seconds()/3600
print("year range",st.intime.dt.year.min(),st.intime.dt.year.max())
print("LOS h quantiles",st.los_h.quantile([.01,.25,.5,.75,.95,.99]).round(2).to_dict(), "neg",(st.los_h<0).sum(), ">48h",(st.los_h>48).sum())
print(st.gender.value_counts(normalize=True).round(3).to_dict())
print(st.arrival_transport.value_counts(normalize=True).round(3).to_dict())
print(st.disposition.value_counts(normalize=True).round(4).to_dict())
rc=st.race.str.upper()
def rg(x):
    for k,v in [('BLACK','Black'),('WHITE','White'),('HISPANIC','Hispanic/Latino'),('LATINO','Hispanic/Latino'),('ASIAN','Asian'),('UNKNOWN','Unknown/Declined'),('DECLINED','Unknown/Declined'),('UNABLE','Unknown/Declined')]:
        if k in x: return v
    return 'Other'
st['race_g']=rc.map(rg)
print(st.race_g.value_counts(normalize=True).round(3).to_dict())
print("admitted(hadm)",st.hadm_id.notna().mean().round(3))
print("stays per subject",st.groupby('subject_id').size().describe().round(2).to_dict())
print("subjects w >=5 stays",(st.groupby('subject_id').size()>=5).mean().round(3))
# 72h return
s=st.sort_values(['subject_id','intime'])
s['next_in']=s.groupby('subject_id').intime.shift(-1)
s['ret72']=((s.next_in-s.outtime).dt.total_seconds()/3600<=72)
s['ret30d']=((s.next_in-s.outtime).dt.total_seconds()/86400<=30)
home=s.disposition=='HOME'
print("72h return after HOME",s.loc[home,'ret72'].mean().round(4),"30d",s.loc[home,'ret30d'].mean().round(4))
print("hour of arrival peak",st.intime.dt.hour.value_counts().sort_index().to_dict())
print("dow",st.intime.dt.dayofweek.value_counts().sort_index().to_dict())
print("adm by race_g",st.groupby('race_g').hadm_id.apply(lambda x:x.notna().mean()).round(3).to_dict())
print("adm by gender",st.groupby('gender').hadm_id.apply(lambda x:x.notna().mean()).round(3).to_dict())
print("LOS median by disp",st.groupby('disposition').los_h.median().round(2).to_dict())

tr=r('triage.csv.gz')
for c in ['temperature','heartrate','resprate','o2sat','sbp','dbp']:
    q=tr[c].quantile([.001,.01,.5,.99,.999]).round(1).to_dict(); print(c,q,"max",tr[c].max())
print("temp<90F or >110",((tr.temperature<90)|(tr.temperature>110)).sum(),"hr>250",(tr.heartrate>250).sum(),"sbp>300",(tr.sbp>300).sum(),"o2>100",(tr.o2sat>100).sum(),"dbp>250",(tr.dbp>250).sum())
pn=pd.to_numeric(tr.pain,errors='coerce'); print("pain numeric share",pn.notna().mean().round(3),"0-10 share",pn.between(0,10).mean().round(3),"median",pn[pn.between(0,10)].median())
print("pain nonnumeric top",tr.pain[pn.isna()&tr.pain.notna()].str.lower().value_counts().head(8).to_dict())
print("acuity",tr.acuity.value_counts(normalize=True).sort_index().round(3).to_dict())
m=st.merge(tr,on=['subject_id','stay_id'])
print("adm by acuity",m.groupby('acuity').hadm_id.apply(lambda x:x.notna().mean()).round(3).to_dict())
print("LOS median by acuity",m.groupby('acuity').los_h.median().round(2).to_dict())
print("acuity mean by race",m.groupby('race_g').acuity.mean().round(3).to_dict())
print("acuity mean by gender",m.groupby('gender').acuity.mean().round(3).to_dict())
cc=tr.chiefcomplaint.str.upper().str.strip()
print("n complaints per stay (comma split) mean",cc.str.split(',').str.len().mean().round(2))
print("top CC",cc.value_counts().head(25).to_dict())
tok=cc.str.split(',').explode().str.strip()
print("top CC tokens",tok.value_counts().head(30).to_dict())

dg=r('diagnosis.csv.gz')
print("icd ver",dg.icd_version.value_counts(normalize=True).round(3).to_dict())
print("dx per stay",dg.groupby('stay_id').size().describe().round(2).to_dict())
def chap(row):
    c=row.icd_code
    if row.icd_version==10 or not (c[0] in 'EV' or c[:3].isdigit()):
        L=c[0]; n=int(c[1:3]) if c[1:3].isdigit() else 0
        m={'A':'01 Enfeksiyon','B':'01 Enfeksiyon','C':'02 Neoplazm','E':'04 Endokrin/Metabolik','F':'05 Mental/Davranışsal','G':'06 Sinir sistemi','I':'09 Dolaşım','J':'10 Solunum','K':'11 Sindirim','L':'12 Deri','M':'13 Kas-iskelet','N':'14 Genitoüriner','O':'15 Gebelik','P':'16 Perinatal','Q':'17 Konjenital','R':'18 Semptom/Bulgular','S':'19 Yaralanma/Zehirlenme','T':'19 Yaralanma/Zehirlenme','V':'20 Dış nedenler','W':'20 Dış nedenler','X':'20 Dış nedenler','Y':'20 Dış nedenler','Z':'21 Sağlık hizmeti/Z kodları'}
        if L=='D': return '02 Neoplazm' if n<50 else '03 Kan/İmmün'
        if L=='H': return '07 Göz' if n<60 else '08 Kulak'
        return m.get(L,'?')
    if c[0]=='E': return '20 Dış nedenler'
    if c[0]=='V': return '21 Sağlık hizmeti/Z kodları'
    n=int(c[:3])
    for hi,lab in [(139,'01 Enfeksiyon'),(239,'02 Neoplazm'),(279,'04 Endokrin/Metabolik'),(289,'03 Kan/İmmün'),(319,'05 Mental/Davranışsal'),(359,'06 Sinir sistemi'),(379,'07 Göz'),(389,'08 Kulak'),(459,'09 Dolaşım'),(519,'10 Solunum'),(579,'11 Sindirim'),(629,'14 Genitoüriner'),(679,'15 Gebelik'),(709,'12 Deri'),(739,'13 Kas-iskelet'),(759,'17 Konjenital'),(779,'16 Perinatal'),(799,'18 Semptom/Bulgular'),(999,'19 Yaralanma/Zehirlenme')]:
        if n<=hi: return lab
dg['chap']=dg.apply(chap,axis=1)
p=dg[dg.seq_num==1]
print("primary dx chapters",p.chap.value_counts(normalize=True).round(3).to_dict())
print("all dx chapters",dg.chap.value_counts(normalize=True).round(3).to_dict())
print("top primary titles",p.icd_title.str.upper().value_counts().head(25).to_dict())
pm=p.merge(st[['stay_id','hadm_id','los_h']],on='stay_id')
print("adm by primary chapter",pm.groupby('chap').hadm_id.apply(lambda x:x.notna().mean()).round(3).to_dict())

mr=r('medrecon.csv.gz')
n=mr.groupby('stay_id').name.nunique()
print("medrecon meds/stay",n.describe().round(2).to_dict(),">=5",(n>=5).mean().round(3),">=10",(n>=10).mean().round(3))
print("top etc",mr.etcdescription.value_counts().head(20).to_dict())
mrs=st.merge(n.rename('nmed'),left_on='stay_id',right_index=True,how='left')
mrs['nmed']=mrs.nmed.fillna(0); mrs['pb']=pd.cut(mrs.nmed,[-1,0,4,9,1000],labels=['0','1-4','5-9','10+'])
print("adm by polypharmacy",mrs.groupby('pb',observed=True).hadm_id.apply(lambda x:x.notna().mean()).round(3).to_dict())
px=r('pyxis.csv.gz')
print("top pyxis",px.name.str.upper().value_counts().head(25).to_dict())
print("pyxis meds/stay",px.groupby('stay_id').size().describe().round(2).to_dict())
vs=r('vitalsign.csv.gz')
print("vitals rows/stay",vs.groupby('stay_id').size().describe().round(2).to_dict())
print("rhythm top",vs.rhythm.str.lower().value_counts().head(10).to_dict())
