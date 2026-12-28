"""Rank opportunities by the rule in METHOD.md. Input: a JSON file. Prints markdown tables. Scoring arithmetic only."""
import json, sys

K = ["now", "future", "safety", "diff", "money", "open", "demo", "cheap"]
rows = json.load(open(sys.argv[1]))
for r in rows:
    assert len(r["s"]) == 8 and all(isinstance(x, int) and 1 <= x <= 5 for x in r["s"]), r["id"]
    d = dict(zip(K, r["s"]))
    r["sum"] = sum(r["s"])
    r["demand2"] = r["sum"] + d["now"] + d["future"]
    r["safety2"] = r["sum"] + d["safety"]
    r["ok"] = all(r["gates"])
    r["d"] = d

def order(key):
    return sorted((r for r in rows if r["ok"]), key=lambda r: (-r[key], -r["d"]["diff"], -r["d"]["now"]))

print("| id | " + " | ".join(K) + " | sum | gates |")
print("|---|" + "---|" * 10)
for r in sorted(rows, key=lambda r: (not r["ok"], -r["sum"], -r["d"]["diff"], -r["d"]["now"])):
    print("| %s | %s | %d | %s |" % (r["id"], " | ".join(map(str, r["s"])), r["sum"], "".join("Y" if g else "n" for g in r["gates"])))
for key in ("sum", "demand2", "safety2"):
    print("\n%s: %s" % (key, "  >  ".join("%s (%d)" % (r["id"], r[key]) for r in order(key))))
print("\nLeader by criterion:")
for i, k in enumerate(K):
    top = max(r["s"][i] for r in rows)
    print("  %s: %d  %s" % (k, top, ", ".join(r["id"] for r in rows if r["s"][i] == top)))
