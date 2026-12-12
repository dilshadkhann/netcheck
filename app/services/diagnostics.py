import socket
import ssl
import time
import urllib.request
import urllib.error
import certifi

CHECK_URL = "https://www.google.com/generate_204"
DOWNLOAD_BYTES = 5000000
DOWNLOAD_URL = "https://speed.cloudflare.com/__down?bytes=%d" % DOWNLOAD_BYTES
UPLOAD_URL = "https://speed.cloudflare.com/__up"


def context():
    return ssl.create_default_context(cafile=certifi.where())


def http_probe(timeout=6):
    start = time.perf_counter()
    req = urllib.request.Request(
        CHECK_URL, headers={"User-Agent": "NetCheck/2.2"}
    )
    with urllib.request.urlopen(req, timeout=timeout, context=context()) as r:
        if r.status >= 500:
            raise RuntimeError("Remote server error")
    return (time.perf_counter() - start) * 1000


def connectivity(probes=5, progress=None):
    """progress(done, total) is optional and called after every probe."""
    results, errors = [], []
    for i in range(probes):
        try:
            results.append(http_probe())
        except Exception as exc:
            errors.append(str(exc))
        if progress:
            try:
                progress(i + 1, probes)
            except Exception:
                pass
        time.sleep(0.25)

    loss = ((probes - len(results)) / probes) * 100
    if not results:
        raise RuntimeError(errors[0] if errors else "No successful probes")

    avg = sum(results) / len(results)
    jitter = (
        sum(abs(results[i] - results[i-1]) for i in range(1, len(results)))
        / (len(results)-1)
        if len(results) > 1 else 0
    )
    return {
        "latency": avg,
        "jitter": jitter,
        "loss": loss,
        "successful": len(results),
        "total": probes,
    }


def dns_test(host="cloudflare.com"):
    start = time.perf_counter()
    addresses = socket.getaddrinfo(host, 443, type=socket.SOCK_STREAM)
    elapsed = (time.perf_counter() - start) * 1000
    unique = sorted({item[4][0] for item in addresses})
    return {"host": host, "latency": elapsed, "addresses": unique}


def download_test(progress=None):
    """Same measurement as before; progress(mbps_so_far, fraction_done) is optional."""
    req = urllib.request.Request(
        DOWNLOAD_URL, headers={"User-Agent": "NetCheck/2.2"}
    )
    start = time.perf_counter()
    total = 0
    last = start
    with urllib.request.urlopen(req, timeout=30, context=context()) as r:
        while True:
            chunk = r.read(65536)
            if not chunk:
                break
            total += len(chunk)
            now = time.perf_counter()
            if progress and now - last >= 0.12 and now > start:
                last = now
                try:
                    progress((total * 8 / (now - start)) / 1_000_000, min(1.0, total / DOWNLOAD_BYTES))
                except Exception:
                    pass
    elapsed = time.perf_counter() - start
    if total == 0 or elapsed <= 0:
        raise RuntimeError("Download test returned no data")
    return (total * 8 / elapsed) / 1_000_000, total


def upload_test():
    payload = b"n" * 1_000_000
    req = urllib.request.Request(
        UPLOAD_URL,
        data=payload,
        headers={
            "User-Agent": "NetCheck/2.2",
            "Content-Type": "application/octet-stream",
        },
        method="POST",
    )
    start = time.perf_counter()
    with urllib.request.urlopen(req, timeout=30, context=context()) as r:
        r.read(1024)
    elapsed = time.perf_counter() - start
    if elapsed <= 0:
        raise RuntimeError("Invalid upload duration")
    return (len(payload) * 8 / elapsed) / 1_000_000, len(payload)
