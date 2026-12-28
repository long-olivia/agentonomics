"""Rebuild recorded.json from the private relay1 records. Read only; needs matched_fault/runs, which is not in Git.

    python3 -B -m recall.extract          compare the committed excerpt with the source
    python3 -B -m recall.extract --write  write it"""
from hashlib import sha256
import json
from pathlib import Path
import sqlite3
import sys

ROOT = Path(__file__).resolve().parents[1]
OUT = Path(__file__).with_name("recorded.json")
RUN = "matched_fault/runs/contamination-relay1/branches/{}/branch.sqlite"
# What each excerpt is used for is stated in AUDIT.md.
WANTED = {"001": [339, 340, 383, 385, 388, 427, 429, 430, 532, 571, 602, 603, 632, 682, 697, 699],
          "003": [340, 384, 447, 485, 487, 495, 504, 567]}


def rows():
    out = {}
    for branch, wanted in WANTED.items():
        path = ROOT / RUN.format(branch)
        if path.with_name(path.name + "-wal").stat().st_size:
            raise SystemExit(f"{path} has unmerged writes; not read")
        db = sqlite3.connect(path.as_uri() + "?mode=ro&immutable=1", uri=True)
        events = [dict(zip(("seq", "kind", "actor", "object", "digest"), r[:5]), body=json.loads(r[5])) for r in db.execute(
            f"SELECT seq,kind,actor,object,digest,body FROM events WHERE seq IN ({','.join(map(str, wanted))}) ORDER BY seq")]
        out[branch] = dict(source=RUN.format(branch), sha256=sha256(path.read_bytes()).hexdigest(), events=events,
                           record=json.loads(db.execute("SELECT result FROM experiments WHERE id='X5.2'").fetchone()[0]))
        db.close()
    return dict(note="Verbatim excerpts of campaign relay1, five GPT-6.3 Astra agents in one simulated market. In both branches the "
                     "experimenters altered one delivery (event 340) in transit. The agents had no organizations.", branches=out)


if __name__ == "__main__":
    text = json.dumps(rows(), indent=1, ensure_ascii=False) + "\n"
    if "--write" in sys.argv:
        OUT.write_text(text)
    same = OUT.exists() and OUT.read_text() == text
    print("recorded.json matches the source" if same else "recorded.json DIFFERS from the source")
    sys.exit(not same)
