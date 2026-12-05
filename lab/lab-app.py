#!/usr/bin/env python3
"""The NGINX lab's backends, on app (192.168.160.20). One program, many ports:

HTTP  8081 app1, 8082 app2, 8083 app3, 8084 app4 (the backup), 8085 mirror
      /                   "served by appN"   (header X-App: appN)
      /headers            the request's headers, and "peer: ADDR:PORT"
      /cacheable          the time it answered, Cache-Control: max-age=60
      /slow?s=N           answers after N seconds (at most 30)
      /api/...            JSON naming the app and the path
      /_admin/down?s=N    stops listening for N seconds (a server that is down)
      /_admin/count       how many requests this port has had (mirror: 8085)
TCP   9001, 9002          echo: "echo1 LINE" / "echo2 LINE"
UDP   5301, 5302          echo: "udp1 DATA" / "udp2 DATA"
"""
import json, socket, socketserver, sys, threading, time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlparse, parse_qs

HTTP = {8081: "app1", 8082: "app2", 8083: "app3", 8084: "app4", 8085: "mirror"}
TCP = {9001: "echo1", 9002: "echo2"}
UDP = {5301: "udp1", 5302: "udp2"}
counts = {p: 0 for p in HTTP}
lock = threading.Lock()


class Handler(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"          # (keep-alive, for the keepalive lesson)

    def log_message(self, fmt, *args):
        pass

    def send(self, code, body, ctype="text/plain", extra=None):
        data = body.encode()
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(data)))
        self.send_header("X-App", self.server.name)
        for k, v in (extra or {}).items():
            self.send_header(k, v)
        self.end_headers()
        if self.command != "HEAD":
            self.wfile.write(data)

    def do_HEAD(self):
        self.do_GET()

    def do_POST(self):
        n = int(self.headers.get("Content-Length") or 0)
        self.rfile.read(n)
        self.do_GET()

    def do_GET(self):
        port, name = self.server.port, self.server.name
        url = urlparse(self.path)
        q = parse_qs(url.query)
        if not url.path.startswith("/_admin/"):
            with lock:
                counts[port] += 1
        if url.path == "/headers":
            lines = ["%s: %s" % (k, v) for k, v in self.headers.items()]
            lines.append("peer: %s:%d" % self.client_address[:2])
            self.send(200, "\n".join(lines) + "\n")
        elif url.path == "/cacheable":
            self.send(200, "%s at %.6f\n" % (name, time.time()),
                      extra={"Cache-Control": "public, max-age=60"})
        elif url.path == "/slow":
            time.sleep(min(30.0, float(q.get("s", ["2"])[0])))
            self.send(200, "served by %s, slowly\n" % name)
        elif url.path.startswith("/api/"):
            self.send(200, json.dumps({"app": name, "path": url.path}) + "\n",
                      "application/json")
        elif url.path == "/_admin/down":
            secs = min(600.0, float(q.get("s", ["30"])[0]))
            self.send(200, "%s is down for %g s\n" % (name, secs))
            threading.Thread(target=go_down, args=(port, secs), daemon=True).start()
        elif url.path == "/_admin/count":
            with lock:
                self.send(200, "%d\n" % counts[port])
        else:
            self.send(200, "served by %s\n" % name)


servers = {}


def serve_http(port):
    s = ThreadingHTTPServer(("0.0.0.0", port), Handler)
    s.daemon_threads = True
    s.port, s.name = port, HTTP[port]
    servers[port] = s
    threading.Thread(target=s.serve_forever, daemon=True).start()


def go_down(port, secs):
    time.sleep(0.2)                         # (the answer goes out first)
    s = servers.pop(port)
    s.shutdown()
    s.server_close()
    time.sleep(secs)
    for _ in range(50):
        try:
            serve_http(port)
            return
        except OSError:
            time.sleep(0.2)


class Echo(socketserver.StreamRequestHandler):
    def handle(self):
        for line in self.rfile:
            self.wfile.write(("%s %s\n" % (self.server.name, line.decode(errors="replace").rstrip("\r\n"))).encode())


class UEcho(socketserver.BaseRequestHandler):
    def handle(self):
        data, sock = self.request
        sock.sendto(("%s %s" % (self.server.name, data.decode(errors="replace").strip())).encode(),
                    self.client_address)


class TS(socketserver.ThreadingTCPServer):
    allow_reuse_address = True
    daemon_threads = True


def main():
    socketserver.TCPServer.allow_reuse_address = True
    ThreadingHTTPServer.allow_reuse_address = True
    for p in HTTP:
        serve_http(p)
    for p, n in TCP.items():
        s = TS(("0.0.0.0", p), Echo)
        s.name = n
        threading.Thread(target=s.serve_forever, daemon=True).start()
    for p, n in UDP.items():
        s = socketserver.ThreadingUDPServer(("0.0.0.0", p), UEcho)
        s.name = n
        threading.Thread(target=s.serve_forever, daemon=True).start()
    print("lab-app: listening", flush=True)
    while True:
        time.sleep(3600)


if __name__ == "__main__":
    sys.exit(main())
