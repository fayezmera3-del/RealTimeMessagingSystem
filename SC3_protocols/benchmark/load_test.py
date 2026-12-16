"""Latency and scalability test against a RUNNING server.

  1. Start the server on the laptop:      python S1_server/server.py     (delete S4_database/chat.db first for a clean run)
  2. Run this from any computer on the same Wi-Fi:
         python SC3_protocols/benchmark/load_test.py <laptop-ip>
     (use "localhost" on the laptop itself). Needs: pip install websockets

History size - login + history replay time with 10, 100 and 1000 stored messages (median of 10 logins).
Latency      - one sender, one receiver, 200 private messages, per protocol.
               Time from "send" until the receiver gets the message (ms).
Scalability  - N clients online, one group message, time until ALL others got it.
Run it near the access point and far from it to get the "network conditions" metric.
"""
import asyncio
import os
import statistics
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
from websockets.asyncio.client import connect

from SC3_protocols import protocol_a, protocol_b

HOST = sys.argv[1] if len(sys.argv) > 1 else "localhost"
RUN = format(int(time.time()) % 1000000, "d")  # new user names on every run
PROTOCOLS = {"A": protocol_a, "B": protocol_b}


class Client:
    def __init__(self, name, proto):
        self.name, self.proto, self.codec = name, proto, PROTOCOLS[proto]

    async def send(self, msg):
        await self.ws.send(self.codec.encode(msg))

    async def wait(self, kind, msg_id=None):
        """Read until a message of this type (and id) arrives."""
        while True:
            msg = self.codec.decode(await asyncio.wait_for(self.ws.recv(), 30))
            if msg["type"] == "error":
                raise RuntimeError(msg["reason"])
            if msg["type"] == kind and (msg_id is None or msg["id"] == msg_id):
                return msg

    async def login(self):
        url = f"ws://{HOST}:8765/?proto={self.proto.lower()}"
        self.ws = await connect(url, max_size=None)
        await self.send({"type": "login", "username": self.name, "password": "test1234"})
        history = await self.wait("history")
        return len(history["messages"])

    async def message(self, to, number):
        msg_id = f"{self.name}-{number}"
        await self.send({"type": "message", "id": msg_id, "from": self.name, "to": to,
                         "text": "load test message", "timestamp": int(time.time() * 1000)})
        return msg_id

    async def receive(self, msg_id):
        await self.wait("message", msg_id)
        await self.send({"type": "ack", "id": msg_id})  # stops the server resending it


async def history_test(proto):
    print(f"\nHistory size, protocol {proto}")
    for size in (10, 100, 1000):
        sender = Client(f"hs{proto}{size}_{RUN}", proto)
        reader = Client(f"hr{proto}{size}_{RUN}", proto)
        await reader.login()
        await reader.ws.close()
        await sender.login()
        for i in range(size):
            await sender.wait("ack", await sender.message(reader.name, i))
        await sender.ws.close()

        times = []
        for _ in range(10):
            start = time.perf_counter()
            count = await reader.login()
            times.append((time.perf_counter() - start) * 1000)
            await reader.ws.close()
        print(f"  {size:5} messages: {statistics.median(times):8.2f} ms  (received {count})")


async def latency_test(proto):
    a, b = Client(f"la{proto}_{RUN}", proto), Client(f"lb{proto}_{RUN}", proto)
    await a.login()
    await b.login()
    times = []
    for i in range(200):
        start = time.perf_counter()
        msg_id = await a.message(b.name, i)
        await b.receive(msg_id)
        times.append((time.perf_counter() - start) * 1000)
        await a.wait("ack", msg_id)
    await a.ws.close()
    await b.ws.close()
    times.sort()
    print(f"\nLatency, protocol {proto}: average {statistics.mean(times):.2f} ms, "
          f"median {statistics.median(times):.2f}, p95 {times[189]:.2f}, max {times[-1]:.2f}")


async def scalability_test(proto, n):
    clients = [Client(f"s{proto}{n}_{i}_{RUN}", proto) for i in range(n)]
    for c in clients:
        await c.login()
    sender, others = clients[0], clients[1:]
    group = f"g{proto}{n}_{RUN}"
    await sender.send({"type": "create_group", "group": group,
                       "members": [c.name for c in others]})
    # Wait until everyone has been told about the new group.
    for c in clients:
        while group not in (await c.wait("group_list"))["groups"]:
            pass

    start = time.perf_counter()
    msg_id = await sender.message(f"group:{group}", 0)
    results = await asyncio.gather(*(c.receive(msg_id) for c in others), return_exceptions=True)
    elapsed = (time.perf_counter() - start) * 1000
    got = sum(1 for r in results if r is None)
    print(f"  protocol {proto}, {n:3} clients: {elapsed:8.1f} ms, delivered {got}/{n - 1}")
    await asyncio.gather(*(c.ws.close() for c in clients))


async def main():
    for proto in PROTOCOLS:
        await history_test(proto)
    for proto in PROTOCOLS:
        await latency_test(proto)
    print("\nScalability")
    for n in (10, 50, 100):
        for proto in PROTOCOLS:
            await scalability_test(proto, n)


if __name__ == "__main__":
    asyncio.run(main())
