"""The signed message. It shows who sent which bytes to whom. It says nothing about whether they are right."""
from hashlib import sha256
import json

from . import ed25519

VERSION = "recall/0.2"
FIELDS = {"v", "id", "from", "to", "kind", "time", "body", "sig"}


class Refused(Exception):
    """An incoming message that must have no effect."""


def canonical(value):
    """Sorted keys, no spaces. Decimals travel as strings, since languages print floats differently."""
    def check(v):
        if isinstance(v, float):
            raise ValueError("send decimals as strings")
        if isinstance(v, dict):
            if any(not isinstance(k, str) or not k.isascii() for k in v):
                raise ValueError("keys are ASCII strings")
            v = list(v.values())
        if isinstance(v, (list, tuple)):
            for item in v:
                check(item)
        elif v is not None and not isinstance(v, (str, int)):
            raise ValueError(f"cannot send {type(v).__name__}")
    check(value)
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode()


def digest(value):
    return sha256(canonical(value)).hexdigest()


def seal(seed, sender, to, kind, body, time):
    core = {"v": VERSION, "from": sender, "to": to, "kind": kind, "time": time, "body": body}
    core["id"] = digest(core)
    return core | {"sig": ed25519.sign(seed, canonical(core)).hex()}


def verify(envelope, me, directory):
    """Return the sender, or refuse. ``directory`` maps agent -> {org, key} and is agreed outside the protocol."""
    if not isinstance(envelope, dict) or set(envelope) != FIELDS or envelope["v"] != VERSION:
        raise Refused("malformed envelope")
    core = {k: v for k, v in envelope.items() if k not in ("sig", "id")}
    sender = envelope["from"]
    if not isinstance(sender, str) or sender not in directory:
        raise Refused("unknown signer")
    if envelope["to"] != me:
        raise Refused("addressed to someone else")
    try:
        genuine = digest(core) == envelope["id"] and ed25519.verify(
            bytes.fromhex(directory[sender]["key"]), canonical(core | {"id": envelope["id"]}), bytes.fromhex(envelope["sig"]))
    except (ValueError, TypeError):
        genuine = False
    if not genuine:
        raise Refused("signature does not match the content")
    if not isinstance(envelope["kind"], str) or not isinstance(envelope["body"], dict):
        raise Refused("malformed envelope")
    return sender
