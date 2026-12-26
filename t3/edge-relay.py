#!/usr/bin/env python3
import os
import select
import socket
import sys
import threading

DEFAULT_TARGETS = "region1.v2.argotunnel.com:7844,region2.v2.argotunnel.com:7844"


def address(value):
    host, _, port = value.rpartition(":")
    return host, int(port)


proxy = os.environ.get("T3_EDGE_PROXY", "").strip()
if not proxy:
    sys.exit("T3_EDGE_PROXY is not set; write it to ~/.config/t3/edge-relay.env")

LISTEN = address(os.environ.get("T3_EDGE_LISTEN", "127.0.0.1:7844"))
UPSTREAM_PROXY = address(proxy)
TARGETS = tuple(
    address(entry.strip())
    for entry in os.environ.get("T3_EDGE_TARGETS", DEFAULT_TARGETS).split(",")
    if entry.strip()
)


def close(sock):
    try:
        sock.close()
    except OSError:
        pass


def pipe(a, b):
    try:
        while True:
            readable, _, _ = select.select([a, b], [], [], 60)
            if not readable:
                continue
            for sock in readable:
                data = sock.recv(65536)
                if not data:
                    return
                (b if sock is a else a).sendall(data)
    except OSError:
        pass
    finally:
        close(a)
        close(b)


def connect_target():
    last_error = None
    for target in TARGETS:
        upstream = None
        try:
            upstream = socket.create_connection(UPSTREAM_PROXY, timeout=15)
            request = (
                f"CONNECT {target[0]}:{target[1]} HTTP/1.1\r\n"
                f"Host: {target[0]}:{target[1]}\r\n"
                "Proxy-Connection: Keep-Alive\r\n\r\n"
            )
            upstream.sendall(request.encode())
            buf = b""
            while b"\r\n\r\n" not in buf:
                chunk = upstream.recv(4096)
                if not chunk:
                    raise RuntimeError("proxy closed")
                buf += chunk
            head, rest = buf.split(b"\r\n\r\n", 1)
            status = head.split(b"\r\n", 1)[0]
            if b" 200 " not in status:
                raise RuntimeError(status.decode(errors="replace"))
            return upstream, rest
        except Exception as exc:
            last_error = exc
            if upstream:
                close(upstream)
    raise RuntimeError(f"all edge targets failed: {last_error}")


def handle(client):
    upstream = None
    try:
        upstream, rest = connect_target()
        if rest:
            client.sendall(rest)
        pipe(client, upstream)
    except Exception as exc:
        print(f"relay error: {exc}", flush=True)
        if upstream:
            close(upstream)
        close(client)


def main():
    server = socket.socket()
    server.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    server.bind(LISTEN)
    server.listen(64)
    print(f"listening {LISTEN[0]}:{LISTEN[1]} via {UPSTREAM_PROXY[0]}:{UPSTREAM_PROXY[1]}", flush=True)
    while True:
        client, _ = server.accept()
        threading.Thread(target=handle, args=(client,), daemon=True).start()


if __name__ == "__main__":
    main()
