import os
import pandas as pd

FOLDER = "gtfs"
print("Files:", sorted(os.listdir(FOLDER)), "\n")

for name in ["stops", "routes", "trips", "stop_times", "shapes"]:
    path = os.path.join(FOLDER, name + ".txt")
    if not os.path.exists(path):
        print(f"{name}.txt: MISSING\n")
        continue
    df = pd.read_csv(path, nrows=2, dtype=str, encoding="utf-8-sig")
    total = sum(1 for _ in open(path, encoding="utf-8-sig")) - 1
    print(f"{name}.txt: {total} rows")
    print("  columns:", list(df.columns))
    print(df.to_string(index=False), "\n")