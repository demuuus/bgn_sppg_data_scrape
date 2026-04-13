import pandas as pd
import re
import html
from io import StringIO

# ===============================
# CONFIG
# ===============================
INPUT_FILE = "sppg_full_combined.csv"
OUTPUT_FILE = "sppg_clean.csv"


# ===============================
# STEP 1: FIX BROKEN ROWS (IN MEMORY)
# ===============================
fixed_lines = []

with open(INPUT_FILE, "r", encoding="utf-8") as f:
    buffer = ""

    for line in f:
        line = line.strip()

        if not line:
            continue

        if re.match(r'^\d+', line):
            if buffer:
                fixed_lines.append(buffer)
            buffer = line
        else:
            buffer += " " + line

    if buffer:
        fixed_lines.append(buffer)

# ===============================
# STEP 2: LOAD INTO DATAFRAME
# ===============================
df = pd.read_csv(StringIO("\n".join(fixed_lines)), engine="python")
print(f"Rows loaded: {len(df)}")

# ===============================
# STEP 3: CLEAN TEXT
# ===============================
def clean_text(text):
    if pd.isna(text):
        return text

    text = str(text)
    text = html.unescape(text)
    text = text.replace('\n', ' ').replace('\r', ' ')
    text = re.sub(r'\s+', ' ', text)
    text = re.sub(r'\s*,\s*', ', ', text)
    text = re.sub(r',+', ',', text)
    text = text.strip(" ,")

    return text

for col in df.columns:
    if df[col].dtype == "object":
        df[col] = df[col].apply(clean_text)

# ===============================
# STEP 4: REMOVE DUPLICATES
# ===============================
df = df.drop_duplicates().reset_index(drop=True)

# ===============================
# STEP 5: SAVE FINAL
# ===============================
df.to_csv(OUTPUT_FILE, index=False)

print(f"Clean complete!")