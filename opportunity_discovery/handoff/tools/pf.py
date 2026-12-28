"""Read several pages at once with fetch.py. Input on stdin, one job per line: URL [TAB grep-regex [TAB max-chars]]"""
import subprocess, sys, os
from concurrent.futures import ThreadPoolExecutor

here = os.path.dirname(os.path.abspath(__file__))

def job(line):
    p = line.rstrip("\n").split("\t")
    cmd = [sys.executable, "-I", os.path.join(here, "fetch.py"), p[0]]
    if len(p) > 1 and p[1]:
        cmd += ["--grep", p[1]]
    cmd += ["--max", p[2] if len(p) > 2 else "4000"]
    try:
        r = subprocess.run(cmd, capture_output=True, text=True, timeout=50)
        return p[0], (r.stdout if r.stdout.strip() else "FAILED: " + r.stderr.strip()[-200:])
    except subprocess.TimeoutExpired:
        return p[0], "FAILED: timeout"

lines = [l for l in sys.stdin if l.strip()]
with ThreadPoolExecutor(8) as ex:
    for url, out in ex.map(job, lines):
        print("\n######## " + url + "\n" + out)
