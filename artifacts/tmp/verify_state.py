import hashlib, os, sqlite3

def sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()

back = r"D:\MIZANIFY\backend"
op = os.path.join(back, "mizanify.db")
test = os.path.join(back, "manual_test.db")

print("OPERATIONAL DB:", op)
print("  exists:", os.path.exists(op), "size:", os.path.getsize(op), "mtime:", os.path.getmtime(op))
print("  sha256:", sha256(op))
print("TEST DB:", test)
print("  exists:", os.path.exists(test), "size:", os.path.getsize(test))

def counts(db):
    con = sqlite3.connect(db)
    cur = con.cursor()
    tables = [r[0] for r in cur.execute("SELECT name FROM sqlite_master WHERE type='table' ORDER BY name")]
    out = {}
    for t in tables:
        try:
            out[t] = cur.execute(f'SELECT COUNT(*) FROM "{t}"').fetchone()[0]
        except Exception as e:
            out[t] = f"ERR:{e}"
    con.close()
    return out

print("\n--- OPERATIONAL COUNTS ---")
for k, v in counts(op).items():
    print(f"  {k}: {v}")
print("\n--- TEST DB COUNTS ---")
for k, v in counts(test).items():
    print(f"  {k}: {v}")

# Backup integrity
bk = r"D:\MIZANIFY\artifacts\backup_task003b_20261126_012032"
total = 0
files = 0
comb = hashlib.sha256()
for root, dirs, fs in os.walk(bk):
    for fn in sorted(fs):
        p = os.path.join(root, fn)
        rel = os.path.relpath(p, bk)
        total += os.path.getsize(p)
        files += 1
        comb.update(rel.encode())
        comb.update(sha256(p).encode())
print("\n--- BACKUP TASK003B ---")
print("  path:", bk)
print("  files:", files, "total bytes:", total)
print("  combined sha256:", comb.hexdigest())