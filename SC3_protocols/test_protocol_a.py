# Student 3 - Protocol A tests. Run from the repo root:   python SC3_protocols/test_protocol_a.py
# Each check encodes a message, decodes it again, and expects the exact same message back.
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.stdout.reconfigure(encoding="utf-8")  # so Windows can print Arabic and emoji

from SC3_protocols.protocol_a import decode, encode

BACKSLASH = "\\"
cases = {
    "arabic": "مرحبا يا صديقي",
    "double quotes": 'he said "hi"',
    "pipe": "a|b|c",
    "backslash": "C:" + BACKSLASH + "path",
    "real newline": "line1\nline2",
    "typed \\n": "typed " + BACKSLASH + "n here",  # a backslash then the letter n
    "emoji": "😀",
    "empty": "",
}

failures = 0
for name, text in cases.items():
    msg = {"type": "message", "id": "amira-1", "from": "amira", "to": "group:General",
           "text": text, "timestamp": 1000}
    wire = encode(msg)
    ok = decode(wire) == msg
    failures += not ok
    print(f"{'PASS' if ok else 'FAIL'}  {name:14} on the wire: {wire}")

# A real newline and a typed \n must stay different after the round trip.
ok = decode(encode({"type": "x", "t": "a\nb"})) != decode(encode({"type": "x", "t": "a" + BACKSLASH + "nb"}))
failures += not ok
print(f"{'PASS' if ok else 'FAIL'}  newline vs typed \\n stay different")

# Bad input must raise ValueError, which the server turns into an "error" reply.
for name, raw in {"not JSON": "hello", "a list": "[1,2]", "no type": '{"x":1}',
                  "bad UTF-8 bytes": b"\xff"}.items():
    try:
        decode(raw)
        print(f"FAIL  {name:14} was accepted")
        failures += 1
    except ValueError:
        print(f"PASS  {name:14} rejected")

print("\nAll tests passed" if failures == 0 else f"\n{failures} test(s) failed")
sys.exit(1 if failures else 0)
