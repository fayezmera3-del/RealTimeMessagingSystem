"""Protocol A (JSON) vs Protocol B (compact text): frame size and encode+decode speed.
Run from the repo root:   python SC3_protocols/benchmark/compare.py
No server needed. Paste the table into the report (metric: protocol comparison)."""
import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
sys.stdout.reconfigure(encoding="utf-8")

from SC3_protocols import protocol_a, protocol_b

short = {"type": "message", "id": "amira-1700000000000-ab12cd", "from": "amira", "to": "group:General",
         "text": "see you at 5?", "timestamp": 1700000000000}
long_ = dict(short, text="x" * 500)
arabic = dict(short, text="مرحبا يا صديقي، كيف حالك اليوم؟")
history = {"type": "history", "messages": [dict(short, id=f"amira-{i}", type="message") for i in range(100)]}
cases = {"short message": short, "500-char message": long_, "Arabic message": arabic, "history (100 msgs)": history}
N = 20000

print(f"{'case':20} {'A bytes':>8} {'B bytes':>8} {'B smaller':>10} {'A us/msg':>9} {'B us/msg':>9}")
for name, msg in cases.items():
    row = []
    for proto in (protocol_a, protocol_b):
        wire = proto.encode(msg)
        assert proto.decode(wire)["type"] == msg["type"]
        start = time.perf_counter()
        for _ in range(N):
            proto.decode(proto.encode(msg))
        row.append((len(wire.encode("utf-8")), (time.perf_counter() - start) / N * 1e6))
    (a_size, a_us), (b_size, b_us) = row
    print(f"{name:20} {a_size:8d} {b_size:8d} {100 - 100 * b_size / a_size:9.0f}% {a_us:9.1f} {b_us:9.1f}")
