"""One agent's gateway as its own process: JSON lines in, JSON lines out. The directory holds its key and journal."""
import json
import os
from pathlib import Path
import secrets
import sys

from . import ed25519
from .envelope import Refused
from .node import Disclosure, Node


def key(folder):
    """The private key never leaves the folder. Returns the seed, made on first use."""
    path = Path(folder) / "key"
    if not path.exists():
        with open(os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600), "wb") as f:
            f.write(secrets.token_bytes(32))
    return path.read_bytes()


def serve(folder, me, seed=None, **fixed):
    """``seed`` and ``fixed`` are for the demonstration, which repeats itself exactly. Predictable keys protect nothing."""
    folder = Path(folder)
    seed = seed or key(folder)
    print(json.dumps(dict(agent=me, key=ed25519.public(seed).hex())), flush=True)
    node = Node(me, seed, json.loads(sys.stdin.readline()), folder / "journal.jsonl", **fixed)
    for line in sys.stdin:
        call, args = json.loads(line)
        try:
            if call not in ("do", "view", "dependencies", "tracking", "outgoing", "receive"):
                raise ValueError("no such call")
            reply = dict(ok=node.do(args.pop("op"), **args) if call == "do" else getattr(node, call)(**args))
        except (Disclosure, Refused, ValueError, TypeError) as why:
            reply = dict(error=type(why).__name__, why=str(why))
        print(json.dumps(reply), flush=True)


if __name__ == "__main__":
    serve(*sys.argv[1:])
