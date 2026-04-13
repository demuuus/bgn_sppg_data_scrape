import pandas as pd
import glob

files = glob.glob("sppg_data_*.csv")

df = pd.concat([pd.read_csv(f) for f in files], ignore_index=True)
df["page"] = pd.to_numeric(df["page"], errors="coerce")
df.sort_values(by=["page", "no"], inplace=True)
df.drop_duplicates(inplace=True)
df.to_csv("sppg_full_combined.csv", index=False)

print("Combined + sorted!")