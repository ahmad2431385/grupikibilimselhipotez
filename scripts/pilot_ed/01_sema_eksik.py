import pandas as pd, sys, os
d=sys.argv[1]
for f in sorted(os.listdir(d)):
    df=pd.read_csv(os.path.join(d,f),low_memory=False)
    print("=====",f,df.shape)
    print(df.dtypes.to_string())
    print("missing %:"); print((df.isna().mean()*100).round(2).to_string())
    print("nunique:"); print(df.nunique().to_string())
