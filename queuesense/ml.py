from pathlib import Path
import joblib
import numpy as np
import pandas as pd
from sklearn.compose import ColumnTransformer
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.impute import SimpleImputer
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder, StandardScaler
from sklearn.ensemble import ExtraTreesClassifier
from sklearn.multiclass import OneVsRestClassifier
from sklearn.linear_model import LogisticRegression

NUM=['age_years','bp_systolic','bp_diastolic','pulse_bpm','temp_c','spo2_pct']
CAT=['sex','pregnant','arrival_mode']
TEXT='text_blob'

def prepare(df):
    x=df.copy()
    for c in NUM:
        x[c]=pd.to_numeric(x[c] if c in x else pd.Series(np.nan,index=x.index),errors='coerce')
    for c in CAT:
        if c not in x:x[c]='unknown'
        x[c]=x[c].fillna('unknown').astype(str).str.lower()
    for c in ['chief_complaint','known_conditions','current_medications']:
        if c not in x:x[c]=''
        x[c]=x[c].fillna('').astype(str)
    x[TEXT]=(x.chief_complaint+' '+x.known_conditions+' '+x.current_medications).str.lower()
    return x

def make_features():
    return ColumnTransformer([
      ('num',Pipeline([('impute',SimpleImputer(strategy='median',add_indicator=True)),('scale',StandardScaler())]),NUM),
      ('cat',OneHotEncoder(handle_unknown='ignore'),CAT),
      ('text',TfidfVectorizer(ngram_range=(1,2),min_df=2,max_features=7000,sublinear_tf=True),TEXT)
    ],remainder='drop')

def train(data_dir='data',model_dir='models'):
    d=Path(data_dir); out=Path(model_dir); out.mkdir(parents=True,exist_ok=True)
    x=prepare(pd.read_csv(d/'intake_train.csv'))
    labels=pd.read_csv(d/'train_labels.csv').set_index('visit_id').loc[x.visit_id]
    models={}
    for name,target in [('triage','triage_level'),('department','department')]:
        pipe=Pipeline([('features',make_features()),('clf',ExtraTreesClassifier(n_estimators=60,min_samples_leaf=4,max_depth=24,class_weight='balanced',n_jobs=2,random_state=42))])
        pipe.fit(x,labels[target]); models[name]=pipe
    flags=sorted({f for cell in labels.red_flags.fillna('') for f in str(cell).split(';') if f})
    matrix=np.column_stack([labels.red_flags.fillna('').apply(lambda s:int(flag in str(s).split(';'))) for flag in flags])
    fp=Pipeline([('features',make_features()),('clf',OneVsRestClassifier(LogisticRegression(max_iter=120,class_weight='balanced',solver='liblinear')))])
    fp.fit(x,matrix)
    joblib.dump({'models':models,'flag_model':fp,'flags_list':flags},out/'queuesense_models.joblib',compress=3)
    return {'rows':len(x),'flags':len(flags),'classes':{k:list(v.named_steps['clf'].classes_) for k,v in models.items()}}

def predict_models(record,bundle):
    x=prepare(pd.DataFrame([record]))
    tri=bundle['models']['triage']; dep=bundle['models']['department']
    tp=tri.predict_proba(x)[0]; dp=dep.predict_proba(x)[0]
    level=int(tri.classes_[int(np.argmax(tp))]); department=str(dep.classes_[int(np.argmax(dp))])
    probs=bundle['flag_model'].predict_proba(x)[0]
    flags=[code for code,prob in zip(bundle['flags_list'],probs) if float(prob)>=0.45]
    return level,department,float(np.max(tp)),flags
