# Student 3 - Protocol B tests. Run from the repo root:   python SC3_protocols/test_protocol_b.py
# Every message is encoded then decoded and must come back identical.
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.stdout.reconfigure(encoding="utf-8")

from SC3_protocols.protocol_b import decode, encode

B = "\\"
texts = ["hello", "مرحبا يا صديقي", 'say "hi"', "a|b|c", "C:" + B + "path", "line1\nline2",
         "typed " + B + "n here", "😀", "", "ends with backslash" + B, "|", "||"]
failures = 0


def check(name, msg):
    global failures
    try:
        wire = encode(msg)
        ok = decode(wire) == msg
    except Exception as exc:  # noqa
        ok, wire = False, repr(exc)
    failures += not ok
    print(f"{'PASS' if ok else 'FAIL'}  {name:22} {wire!r}")


for t in texts:
    check("message " + repr(t)[:12], {"type": "message", "id": "a-1", "from": "a", "to": "group:General",
                                      "text": t, "timestamp": 1000})
check("login", {"type": "login", "username": "ali", "password": "p|w\\1"})
check("join_group", {"type": "join_group", "group": "My Group"})
check("ack", {"type": "ack", "id": "a-1"})
check("delivered", {"type": "delivered", "id": "a-1"})
check("user_list", {"type": "user_list", "users": ["a", "b"], "registered": ["a", "b", "c"]})
check("user_list empty", {"type": "user_list", "users": [], "registered": []})
check("error", {"type": "error", "reason": "bad | thing"})
check("error with id", {"type": "error", "reason": "Unknown user", "id": "a-2"})
m = lambda i, t: {"type": "message", "id": i, "from": "a", "to": "b", "text": t, "timestamp": i and 5}
check("history", {"type": "history", "messages": [m("1", "x\ny"), m("2", "z|")]})
check("history empty", {"type": "history", "messages": []})

for name, raw in {"empty": "", "unknown code": "Z|1", "too few fields": "M|a|b", "bad timestamp": "M|1|a|b|t|xx",
                  "stray newline": "A|1\nA|2", "bad bytes": b"\xff"}.items():
    try:
        decode(raw)
        print(f"FAIL  {name} was accepted")
        failures += 1
    except ValueError:
        print(f"PASS  {name} rejected")

print("\nAll tests passed" if failures == 0 else f"\n{failures} test(s) failed")
sys.exit(1 if failures else 0)
