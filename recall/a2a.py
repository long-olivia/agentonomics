"""Carry a signed envelope in A2A 1.0 objects. A mapping only: no server, and not tested against an A2A implementation.

A deliverable becomes an Artifact. Everything else becomes a Message. A finished A2A task accepts no further messages, so
a later notice is a new Message that names the task in ``referenceTaskIds``."""
URI = "https://example.org/recall/v0.2"      # placeholder, not a published extension


def wrap(envelope):
    part = {"data": envelope, "mediaType": "application/json"}
    common = {"parts": [part], "extensions": [URI], "metadata": {URI: {"kind": envelope["kind"]}}}
    body = envelope["body"]
    if envelope["kind"] == "deliver":
        return {"artifactId": body["deliverable"], "name": "deliverable"} | common
    message = {"messageId": envelope["id"], "role": "ROLE_USER"} | common
    if "commitment" in body:
        message["referenceTaskIds"] = [body["commitment"]]
    return message


def unwrap(thing):
    if URI not in thing.get("extensions", ()) or len(thing.get("parts", ())) != 1:
        raise ValueError("not a recall object")
    return thing["parts"][0]["data"]
