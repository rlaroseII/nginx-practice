---
title: A backend on a Unix socket
section: Reverse proxy
learn: proxy_pass to unix:, an upstream of sockets, socket permissions
lab: clean
---
# A backend on a Unix socket

An application on lb itself listens on a Unix socket,
`/run/lab-sock/app.sock`, not on a network port: the way PHP-FPM, gunicorn
or uWSGI often run beside NGINX. A socket is a file that programs on the
same machine connect to, faster than TCP and invisible from outside. In
this lesson you put that application on the web.

```setup
set -e
firewall-cmd -q --permanent --add-service=http
firewall-cmd -q --reload
semanage permissive -a httpd_t
cat > /usr/local/bin/lab-sock.py <<'X'
#!/usr/bin/env python3
"""The socket lesson's application: HTTP on /run/lab-sock/app.sock."""
import os, socketserver
from http.server import BaseHTTPRequestHandler

PATH = "/run/lab-sock/app.sock"

class Handler(BaseHTTPRequestHandler):
    def address_string(self):
        return "unix"

    def log_message(self, *args):
        pass

    def do_GET(self):
        body = ("served over a socket, for %s\n" % self.path).encode()
        self.send_response(200)
        self.send_header("Content-Type", "text/plain")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

class Server(socketserver.ThreadingMixIn, socketserver.UnixStreamServer):
    daemon_threads = True

os.makedirs(os.path.dirname(PATH), exist_ok=True)
try:
    os.unlink(PATH)
except FileNotFoundError:
    pass
s = Server(PATH, Handler)
os.chmod(PATH, 0o666)
s.serve_forever()
X
chmod 755 /usr/local/bin/lab-sock.py
pkill -f lab-sock.py || true
setsid python3 /usr/local/bin/lab-sock.py </dev/null >/dev/null 2>&1 &
for i in $(seq 20); do [ -S /run/lab-sock/app.sock ] && break; sleep 0.25; done
systemctl enable -q --now nginx
```

> This lesson's lb runs NGINX's SELinux domain permissive (as in the
> stream lesson): the socket, not SELinux, is the subject. On a real
> server the socket's type and an allow rule (or a boolean such as
> `httpd_can_network_connect` for TCP) decide it; `ausearch -m AVC` says.
>
> NGINX's worker (user nginx) opens the socket, so it needs write
> permission on the socket file and search permission on its folders.
> A socket has no port: nothing to open in the firewall, nothing for
> anything off this machine to reach.

## Proxy to the socket
Make the name `sock.lab.example` pass every request to the socket, with `proxy_pass http://unix:/run/lab-sock/app.sock;`. From app it should say `served over a socket`. Check it yourself: `curl -H 'Host: sock.lab.example' http://127.0.0.1/`.

> The address is written `unix:` then the socket's path. If you add a
> URI after it, a colon ends the path:
> `http://unix:/run/app.sock:/api/`.
>
> The worker (user nginx) opens the socket, so it needs write permission
> on the socket file and search (x) permission on every folder above it.
> If you get 502, the error log says which: "Permission denied" or "No
> such file or directory".

```hint
The step gives the form. If it fails, the error log says whether it is the path, the permissions, or SELinux.
```

```check host=app
# why: sock.lab.example does not get the answer from the socket
curl -s --max-time 5 -H 'Host: sock.lab.example' http://lb/x | grep -qx 'served over a socket, for /x'
```

```solution
cat > /etc/nginx/conf.d/sock.conf <<'X'
server {
    listen 80;
    server_name sock.lab.example;
    location / {
        proxy_pass http://unix:/run/lab-sock/app.sock;
    }
}
X
nginx -t -q && systemctl reload nginx
```

## As an upstream
Make the socket an upstream named `sockapp`, with `server unix:/run/lab-sock/app.sock;`, and proxy to that instead. An upstream can mix sockets and network addresses, and gets the pool's features (keepalive, failover). Check it yourself: `nginx -T | grep -A2 'upstream sockapp'`, and the page still answers.

> ```
> upstream sockapp {
>     server unix:/run/lab-sock/app.sock;
> }
> ```
>
> and `proxy_pass http://sockapp;` in the location.

```hint
An `upstream` takes `server unix:PATH;` like an address; proxy_pass then names the upstream.
```

```check
# why: there is no upstream sockapp with the socket, proxied to and answering
nginx -T 2>/dev/null | grep -Eq '^[[:space:]]*server[[:space:]]+unix:/run/lab-sock/app\.sock;' &&
nginx -T 2>/dev/null | grep -Eq 'proxy_pass[[:space:]]+http://sockapp;' &&
curl -s --max-time 5 -H 'Host: sock.lab.example' http://127.0.0.1/y | grep -qx 'served over a socket, for /y'
```

```solution
sed -i '1i upstream sockapp {\n    server unix:/run/lab-sock/app.sock;\n}\n' /etc/nginx/conf.d/sock.conf
sed -i 's|proxy_pass http://unix:/run/lab-sock/app.sock;|proxy_pass http://sockapp;|' /etc/nginx/conf.d/sock.conf
nginx -t -q && systemctl reload nginx
```
