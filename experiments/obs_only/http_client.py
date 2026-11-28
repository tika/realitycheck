"""Exercise the official /act route over a fixed loopback connection inside Docker."""

import http.client, json, sys, time


def post(path, data=None):
    conn = http.client.HTTPConnection("127.0.0.1", 8080, timeout=100)
    try:
        conn.request(
            "GET" if data is None else "POST",
            path,
            data,
            {"Content-Type": "application/json"},
        )
        res = conn.getresponse()
        if res.status != 200:
            raise RuntimeError(res.read().decode()[:500])
        return json.loads(res.read())
    finally:
        conn.close()


deadline = time.monotonic() + 1800
while time.monotonic() < deadline:
    try:
        status = post("/readyz")
    except (
        ConnectionRefusedError,
        ConnectionResetError,
        http.client.RemoteDisconnected,
    ):
        time.sleep(1)
        continue
    if status.get("error"):
        raise RuntimeError(status["error"])
    if status["ready"]:
        break
    time.sleep(1)
else:
    raise RuntimeError("Readiness timeout")
print("READY", flush=True)
for line in sys.stdin:
    print(json.dumps(post("/act", line.encode())), flush=True)
