"""Protocol A (JSON over WebSocket) vs Protocol B (JSON over HTTP + long-polling).

Run against a RUNNING server:
  1. python S1_server/server.py
  2. python SC3_protocols/benchmark/http_vs_ws.py            (or: ... http_vs_ws.py <laptop-ip>)

It measures, for 100 private messages from one user to another:
  - latency: time from "sender sends" until "receiver has the message" (ms)
  - bytes on the wire for one message, counting the sender's send and the receiver's receive
    (A: WebSocket frames; B: the full HTTP requests and responses, headers included)
And scalability: with 10, 50 and 100 users online, one group message, time until every
other member has received it.

How B is measured: every HTTP request is written by hand on a plain TCP socket, so we can
count exactly how many bytes go out and come back. The server speaks HTTP/1.0, so it closes
the connection after each answer: one request = one new TCP connection.
"""
import asyncio
import json
import os
import socket
import statistics
import sys
import threading
import time

from websockets.asyncio.client import connect

HOST = sys.argv[1] if len(sys.argv) > 1 else "localhost"
# Turn the name into an IPv4 address once. Otherwise Windows tries IPv6 (::1) first for
# "localhost", the server only listens on IPv4, and every new TCP connection waits ~2 s.
HOST = socket.gethostbyname(HOST)
HTTP_PORT = 8000
WS_PORT = 8765
COUNT = 100
RUN = str(int(time.time()))[-6:]  # unique usernames and ids for every run
PASSWORD = "bench1234"


# ---------------------------------------------------------------------------
# Protocol B helpers: raw HTTP over a TCP socket, counting bytes
# ---------------------------------------------------------------------------

def http(method, path, body=None, token=None):
    """Send one HTTP request. Returns (status, json_body, bytes_sent, bytes_received)."""
    data = json.dumps(body).encode("utf-8") if body is not None else b""
    lines = [f"{method} {path} HTTP/1.1", f"Host: {HOST}:{HTTP_PORT}", "Connection: close"]
    if token:
        lines.append("Authorization: Bearer " + token)
    if body is not None:
        lines += ["Content-Type: application/json", f"Content-Length: {len(data)}"]
    request = ("\r\n".join(lines) + "\r\n\r\n").encode("ascii") + data

    for attempt in range(5):
        try:
            with socket.create_connection((HOST, HTTP_PORT), timeout=40) as sock:
                sock.sendall(request)
                response = b""
                while chunk := sock.recv(65536):  # read until the server closes the connection
                    response += chunk
            break
        except (ConnectionResetError, ConnectionRefusedError):
            # Python's HTTP server queues only 5 waiting connections; with many users at once
            # Windows may reset the extra ones. A real browser retries too.
            time.sleep(0.2)
    else:
        raise ConnectionError("server kept resetting the connection")

    head, _, payload = response.partition(b"\r\n\r\n")
    status = int(head.split()[1])
    return status, json.loads(payload or b"{}"), len(request), len(response)


def b_login(name):
    status, reply, _, _ = http("POST", "/api/login", {"username": name, "password": PASSWORD})
    assert status == 200, reply
    token = reply["token"]
    http("GET", "/api/poll", token=token)  # empty the mailbox (group list, history, user list)
    return token


def b_latency():
    a, b = f"httpa{RUN}", f"httpb{RUN}"
    ta, tb = b_login(a), b_login(b)
    times, sizes = [], []

    for i in range(COUNT):
        mid = f"{a}-{i}"
        got = {}

        def receiver():
            # The receiver's long-poll: waits at the server until the message arrives.
            while True:
                status, reply, sent, received = http("GET", "/api/poll", token=tb)
                for m in reply.get("messages", []):
                    if m.get("type") == "message" and m.get("id") == mid:
                        got["time"] = time.perf_counter()
                        got["bytes"] = sent + received
                        return

        poller = threading.Thread(target=receiver)
        poller.start()
        time.sleep(0.05)  # let the poll reach the server and start waiting

        start = time.perf_counter()
        status, reply, sent, received = http("POST", "/api/send", {
            "id": mid, "from": a, "to": b, "text": "ping " + str(i),
            "timestamp": int(time.time() * 1000)}, ta)
        assert status == 200, reply
        poller.join()

        times.append((got["time"] - start) * 1000)
        sizes.append(sent + received + got["bytes"])
        http("POST", "/api/ack", {"id": mid}, tb)  # like a real browser: say "delivered"

    return times, sizes


# ---------------------------------------------------------------------------
# Protocol A helpers: WebSocket, JSON frames
# ---------------------------------------------------------------------------

def ws_frame_size(payload_bytes, from_client):
    """Bytes of one WebSocket frame: 2-byte header, +2 or +8 for longer payloads,
    +4 mask bytes for client -> server frames (RFC 6455)."""
    header = 2 if payload_bytes < 126 else 4 if payload_bytes < 65536 else 10
    return header + (4 if from_client else 0) + payload_bytes


async def a_login(name):
    # max_queue=None: keep reading frames even while we don't look at them, so the many
    # user_list updates during the scalability test never block the server's keep-alive pings.
    ws = await connect(f"ws://{HOST}:{WS_PORT}/", max_size=None, max_queue=None)
    await ws.send(json.dumps({"type": "login", "username": name, "password": PASSWORD}))
    while json.loads(await asyncio.wait_for(ws.recv(), 30))["type"] != "history":
        pass  # the server sends "history" once the login is complete
    return ws


async def a_latency():
    a, b = f"wsa{RUN}", f"wsb{RUN}"
    wa, wb = await a_login(a), await a_login(b)
    times, sizes = [], []

    for i in range(COUNT):
        mid = f"{a}-{i}"
        frame = json.dumps({"type": "message", "id": mid, "from": a, "to": b,
                            "text": "ping " + str(i), "timestamp": int(time.time() * 1000)},
                           ensure_ascii=False, separators=(",", ":"))
        start = time.perf_counter()
        await wa.send(frame)
        while True:  # wait for this message on the receiver's connection
            raw = await asyncio.wait_for(wb.recv(), 15)
            msg = json.loads(raw)
            if msg.get("type") == "message" and msg.get("id") == mid:
                break
        times.append((time.perf_counter() - start) * 1000)
        sent = ws_frame_size(len(frame.encode("utf-8")), from_client=True)
        received = ws_frame_size(len(raw.encode("utf-8")), from_client=False)
        sizes.append(sent + received)
        await wb.send(json.dumps({"type": "ack", "id": mid}))  # say "delivered"

    await wa.close()
    await wb.close()
    return times, sizes


# ---------------------------------------------------------------------------
# Scalability: N users online, one group message, time until ALL others have it
# ---------------------------------------------------------------------------

async def a_scale(n):
    names = [f"wss{n}x{i}r{RUN}" for i in range(n)]
    sockets = [await a_login(name) for name in names]
    group = f"wsg{n}{RUN}"
    await sockets[0].send(json.dumps({"type": "create_group", "group": group, "members": names[1:]}))
    await asyncio.sleep(1)  # let the group be created
    mid = f"{names[0]}-group"

    async def wait_for(ws):
        while True:
            msg = json.loads(await asyncio.wait_for(ws.recv(), 30))
            if msg.get("type") == "message" and msg.get("id") == mid:
                return

    start = time.perf_counter()
    await sockets[0].send(json.dumps({"type": "message", "id": mid, "from": names[0], "to": "group:" + group,
                                      "text": "hello everyone", "timestamp": int(time.time() * 1000)}))
    await asyncio.gather(*(wait_for(ws) for ws in sockets[1:]))
    ms = (time.perf_counter() - start) * 1000
    for ws in sockets:
        await ws.close()
    return ms


def b_scale(n):
    names = [f"hts{n}x{i}r{RUN}" for i in range(n)]
    tokens = [b_login(name) for name in names]
    group = f"htg{n}{RUN}"
    http("POST", "/api/group", {"type": "create_group", "group": group, "members": names[1:]}, tokens[0])
    time.sleep(1)
    for t in tokens[1:]:
        http("GET", "/api/poll", token=t)  # take the new group list out of every mailbox
    mid = f"{names[0]}-group"
    done = []

    def receiver(token):  # one long-poll per member, like N phones
        while True:
            _, reply, _, _ = http("GET", "/api/poll", token=token)
            if any(m.get("id") == mid for m in reply.get("messages", [])):
                done.append(time.perf_counter())
                return

    pollers = [threading.Thread(target=receiver, args=(t,)) for t in tokens[1:]]
    for p in pollers:
        p.start()
    time.sleep(0.5)  # let all polls reach the server
    start = time.perf_counter()
    http("POST", "/api/send", {"id": mid, "from": names[0], "to": "group:" + group,
                               "text": "hello everyone", "timestamp": int(time.time() * 1000)}, tokens[0])
    for p in pollers:
        p.join()
    return (max(done) - start) * 1000


# ---------------------------------------------------------------------------

def report(name, times, sizes):
    times = sorted(times)
    print(f"{name:28} avg {statistics.mean(times):6.2f} ms   median {statistics.median(times):6.2f} ms   "
          f"p95 {times[int(len(times) * 0.95)]:6.2f} ms   bytes/message {statistics.mean(sizes):6.0f}")


def main():
    print(f"{COUNT} private messages per protocol, server {HOST}\n")
    a_times, a_sizes = asyncio.run(a_latency())
    report("Protocol A (WebSocket)", a_times, a_sizes)
    b_times, b_sizes = b_latency()
    report("Protocol B (HTTP long-poll)", b_times, b_sizes)
    print(f"\nB uses {statistics.mean(b_sizes) / statistics.mean(a_sizes):.1f}x the bytes of A per message.")

    print("\nScalability: one group message, time until every other member has it")
    for n in (10, 50, 100):
        a_ms = asyncio.run(a_scale(n))
        b_ms = b_scale(n)
        print(f"  {n:3d} users   A {a_ms:8.1f} ms   B {b_ms:8.1f} ms")


if __name__ == "__main__":
    main()
