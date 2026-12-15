"""Latency and scalability test against a RUNNING server.

  1. Start the server on the laptop:      python S1_server/server.py     (delete S4_database/chat.db first for a clean run)
  2. Run this from any computer on the same Wi-Fi:
         python SC3_protocols/benchmark/load_test.py <laptop-ip>
     (use "localhost" on the laptop itself). Needs: pip install websockets

Metric 1 - latency: one sender, one receiver, 200 private messages, per protocol.
           Time from "send" until the receiver gets the message (ms).
Metric 2 - scalability: N clients online, one group message, time until ALL others got it.
Run it near the access point and far from it to get the "network conditions" metric.
"""
import asyncio
import json
import os
import statistics
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
from websockets.asyncio.client import connect

from SC3_protocols import protocol_a, protocol_b

HOST = sys.argv[1] if len(sys.argv) > 1 else "localhost"
RUN = str(int(time.time()))[-6:]   # makes usernames and ids unique for every run
PROTOS = {"a": protocol_a, "b": protocol_b}


async def open_client(name, proto):
    ws = await connect(f"ws://{HOST}:8765/?proto={proto}", max_size=None)
    await ws.send(PROTOS[proto].encode({"type": "login", "username": name, "password": "bench1234"}))
    while PROTOS[proto].decode(await asyncio.wait_for(ws.recv(), 60))["type"] != "history":
        pass  # the server sends "history" once the login is complete
    return ws


async def next_message(ws, proto, wanted_id=None, timeout=15):
    """Wait for a live chat message (skips history, user_list, acks). Acks it like a real phone."""
    codec = PROTOS[proto]
    end = time.perf_counter() + timeout
    while time.perf_counter() < end:
        msg = codec.decode(await asyncio.wait_for(ws.recv(), timeout))
        if msg["type"] == "message" and (wanted_id is None or msg["id"] == wanted_id):
            await ws.send(codec.encode({"type": "ack", "id": msg["id"]}))
            return msg
    raise TimeoutError("message not received")


async def latency(proto, count=200):
    a, b = f"lat{proto}a{RUN}", f"lat{proto}b{RUN}"
    wa, wb = await open_client(a, proto), await open_client(b, proto)
    codec, times = PROTOS[proto], []
    for i in range(count):
        mid = f"{a}-{i}"
        start = time.perf_counter()
        await wa.send(codec.encode({"type": "message", "id": mid, "from": a, "to": b,
                                    "text": "ping " + str(i), "timestamp": int(time.time() * 1000)}))
        await next_message(wb, proto, mid)
        times.append((time.perf_counter() - start) * 1000)
    await wa.close(); await wb.close()
    times.sort()
    print(f"latency  proto {proto.upper()}  n={count}  avg {statistics.mean(times):6.2f} ms  "
          f"median {statistics.median(times):6.2f} ms  p95 {times[int(count * .95)]:6.2f} ms  max {times[-1]:6.2f} ms")


async def scalability(proto, n):
    codec = PROTOS[proto]
    names = [f"sc{proto}{n}x{i}r{RUN}" for i in range(n)]
    sockets = await asyncio.gather(*(open_client(name, proto) for name in names))
    group = f"bench{proto}{n}{RUN}"   # a fresh group per test, so old test users do not count
    # Only a group's creator can add members, so the first client creates the group
    # and adds all the other clients (they are registered by their logins above).
    await sockets[0].send(codec.encode({"type": "create_group", "group": group, "members": names[1:]}))
    await asyncio.sleep(1)  # the group is created and saved
    mid = f"{names[0]}-group"
    start = time.perf_counter()
    await sockets[0].send(codec.encode({"type": "message", "id": mid, "from": names[0], "to": "group:" + group,
                                        "text": "hello everyone", "timestamp": int(time.time() * 1000)}))
    got = await asyncio.gather(*(next_message(ws, proto, mid) for ws in sockets[1:]), return_exceptions=True)
    ok = sum(1 for g in got if not isinstance(g, Exception))
    ms = (time.perf_counter() - start) * 1000
    print(f"scale    proto {proto.upper()}  clients={n:4d}  delivered {ok}/{n - 1}  all received after {ms:8.1f} ms")
    await asyncio.gather(*(ws.close() for ws in sockets))


async def main():
    for proto in "ab":
        await latency(proto)
    for n in (10, 50, 100):
        for proto in "ab":
            await scalability(proto, n)
    print("server stats:", json.dumps(json.loads(
        await asyncio.to_thread(lambda: __import__("urllib.request").request.urlopen(f"http://{HOST}:8000/stats").read()))))

asyncio.run(main())
