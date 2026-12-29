"""Cleans the SBA loan file. Every fix is counted in log.json.
Download SBAnational.csv from Kaggle, then run: python clean.py SBAnational.csv"""
import pandas as pd, numpy as np, json, re, sys
RAW=sys.argv[1] if len(sys.argv)>1 else 'SBAnational.csv'
d=pd.read_csv(RAW,dtype=str,low_memory=False); L={}; n=len(d); L['rows']=n
# 1 money saved as text
for c in ('DisbursementGross','BalanceGross','ChgOffPrinGr','GrAppv','SBA_Appv'):
    d[c]=pd.to_numeric(d[c].str.replace(r'[$,\s]','',regex=True))
# 2 yes/no columns: keep Y and N, everything else becomes unknown
for c in ('RevLineCr','LowDoc'):
    L[c+'_kinds']=int(d[c].nunique()); bad=d[c].notna()&~d[c].isin(['Y','N']); L[c+'_bad']=int(bad.sum())
    L[c+'_vals']=d[c].value_counts().to_dict(); d[c]=d[c].where(d[c].isin(['Y','N']))
# 3 years
L['year_bad']=int((~d.ApprovalFY.str.fullmatch(r'\d{4}')).sum()); d['ApprovalFY']=d.ApprovalFY.str[:4].astype(int)
# 4 two-digit years: '68' was read as 2068
for c in ('ApprovalDate','DisbursementDate','ChgOffDate'):
    s=pd.to_datetime(d[c],format='%d-%b-%y'); fut=s.dt.year>2030; L[c+'_future']=int(fut.sum()); d[c]=s.where(~fut,s-pd.DateOffset(years=100))
# 5 zip codes that lost their first zero
L['zip_short']=int((d.Zip.str.len()<5).sum()); d['Zip']=d.Zip.str.zfill(5); L['zip_none']=int((d.Zip=='00000').sum()); d.loc[d.Zip=='00000','Zip']=np.nan
# 6 zeros that mean "not known"
for c,z in (('NAICS','0'),('UrbanRural','0'),('NewExist','0')):
    L[c+'_zero']=int((d[c]==z).sum()); d[c]=d[c].where(d[c]!=z)
# 7 city names
raw=d.City; L['city_before']=int(raw.nunique())
c=raw.str.upper().str.replace(r'\(.*','',regex=True).str.replace(r',.*','',regex=True).str.replace(r"[^A-Z\s]",' ',regex=True).str.replace(r'\s+',' ',regex=True).str.strip()
c=c.str.replace(r'^ST ','SAINT ',regex=True).str.replace(r'^FT ','FORT ',regex=True).str.replace(r'^MT ','MOUNT ',regex=True); c=c.where(c!='')
ST=dict(zip('AL AK AZ AR CA CO CT DE FL GA HI ID IL IN IA KS KY LA ME MD MA MI MN MS MO MT NE NV NH NJ NM NY NC ND OH OK OR PA RI SC SD TN TX UT VT VA WA WV WI WY'.split(),'ALABAMA,ALASKA,ARIZONA,ARKANSAS,CALIFORNIA,COLORADO,CONNECTICUT,DELAWARE,FLORIDA,GEORGIA,HAWAII,IDAHO,ILLINOIS,INDIANA,IOWA,KANSAS,KENTUCKY,LOUISIANA,MAINE,MARYLAND,MASSACHUSETTS,MICHIGAN,MINNESOTA,MISSISSIPPI,MISSOURI,MONTANA,NEBRASKA,NEVADA,NEW HAMPSHIRE,NEW JERSEY,NEW MEXICO,NEW YORK,NORTH CAROLINA,NORTH DAKOTA,OHIO,OKLAHOMA,OREGON,PENNSYLVANIA,RHODE ISLAND,SOUTH CAROLINA,SOUTH DAKOTA,TENNESSEE,TEXAS,UTAH,VERMONT,VIRGINIA,WASHINGTON,WEST VIRGINIA,WISCONSIN,WYOMING'.split(',')))
# "BAKERSFIELD CALIFORNIA" in CA becomes "BAKERSFIELD", when the short name is a city already in that state
seen=set(zip(d.State,c)); c0=c
def cut(q,w):
    if isinstance(w,str) and q in ST:
        for t in (ST[q],q,'CALIF' if q=='CA' else q):
            if w.endswith(' '+t) and (q,w[:-len(t)-1]) in seen: return w[:-len(t)-1]
    return w
c=pd.Series([cut(q,w) for q,w in zip(d.State,c)],index=d.index); L['city_state_cut']=int((c.fillna('')!=c0.fillna('')).sum())
L['city_format']=int(c.nunique())
def ed(a,b,m=2):
    if abs(len(a)-len(b))>m: return 9
    p2=None;p=list(range(len(b)+1))
    for i,x in enumerate(a,1):
        q=[i]+[0]*len(b)
        for j,y in enumerate(b,1):
            q[j]=min(p[j]+1,q[j-1]+1,p[j-1]+(x!=y))
            if i>1 and j>1 and x==b[j-2] and a[i-2]==y: q[j]=min(q[j],p2[j-2]+1)
        if min(q)>m: return 9
        p2,p=p,q
    return p[-1]
# a rare spelling joins a common one only if the state and the first 3 digits of the zip agree
k=pd.DataFrame({'s':d.State,'c':c,'z':d.Zip.str[:3]}).dropna(); fix={}
for (s,z),g in k.groupby(['s','z']):
    v=g.c.value_counts(); big=[(w,m) for w,m in v.items() if m>=25]
    for w,m in v.items():
        if m>3 or len(w)<6: continue
        for b,bm in big:
            if bm>=25*m and b[0]==w[0] and ed(w,b)<=(1 if len(w)<8 else 2): fix[(s,z,w)]=b; break
key=list(zip(d.State,d.Zip.str[:3],c)); c=pd.Series([fix.get(q,q[2]) for q in key],index=d.index)
L['city_after']=int(c.nunique()); L['city_typos']=len(fix); L['city_rows']=int((raw.fillna('')!=c.fillna('')).sum()); d['CityRaw']=raw; d['City']=c
# 8 result missing
L['status_missing']=int(d.MIS_Status.isna().sum()); L['pif_with_chargeoff_date']=int(((d.MIS_Status=='P I F')&d.ChgOffDate.notna()).sum())
d=d[d.MIS_Status.notna()].copy(); d['Failed']=(d.MIS_Status=='CHGOFF').astype(int); L['kept']=len(d)
# 9 years before 1989 hold almost only failed loans; after 2008 many loans are still running
L['before1989']=int((d.ApprovalFY<1989).sum()); L['before1989_fail']=float(d[d.ApprovalFY<1980].Failed.mean())
L['total_lent']=float(d.DisbursementGross.sum())
json.dump(L,open('log.json','w'),indent=1); d.to_csv('loans_clean.csv.gz',index=False)
if __name__=='__main__':
    print(json.dumps(L,indent=1))
