"""Run every analysis query in sql/ (02_ onwards) and save the result to results/<name>.csv"""
import glob, os, sqlite3
import pandas as pd

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
con = sqlite3.connect(os.path.join(ROOT, "data", "gme.db"))
os.makedirs(os.path.join(ROOT, "results"), exist_ok=True)
for f in sorted(glob.glob(os.path.join(ROOT, "sql", "[0-9][0-9]_*.sql"))):
    name = os.path.basename(f)[:-4]
    if name.startswith(("00", "01")):
        continue
    df = pd.read_sql(open(f).read(), con)
    df.to_csv(os.path.join(ROOT, "results", name + ".csv"), index=False)
    print(f"{name}: {len(df)} rows")
