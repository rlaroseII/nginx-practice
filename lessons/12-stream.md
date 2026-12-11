---
title: Layer 4: TCP and UDP
section: Load balancing
learn: the stream context, TCP and UDP upstreams, proxy_responses
lab: clean
---
# Layer 4: TCP and UDP

Not everything is HTTP. NGINX can also balance raw TCP connections and UDP
datagrams, at layer 4, without understanding what is inside: a database, a
mail server, DNS. In this lesson: app's TCP echo servers (ports 9001 and
9002) behind lb's port 7000, and its UDP echo servers (5301 and 5302)
behind lb's port 7053.

```setup
set -e
firewall-cmd -q --permanent --add-service=http
firewall-cmd -q --permanent --add-port=7000/tcp --add-port=7053/udp
firewall-cmd -q --reload
setsebool -P httpd_can_network_connect on
semanage permissive -a httpd_t
systemctl enable -q --now nginx
```

> This lesson's lb runs NGINX's SELinux domain permissive (`semanage
> permissive -a httpd_t`), so binding the new ports is not refused: the
> ports, not SELinux, are the subject here. On a real server label them:
> `semanage port -a -t http_port_t -p tcp 7000`.
>
> `stream {}` sits at the top level of nginx.conf, beside `http {}`, not
> inside it: files in conf.d are included inside http. Put a stream block
> in nginx.conf (or `include /etc/nginx/stream.d/*.conf;` at the top
> level). It needs the stream module (`nginx-mod-stream` on RHEL; nginx.conf
> loads modules from /usr/share/nginx/modules). In stream there are no
> locations, headers or URIs: just bytes to a server.

## TCP
On port 7000, balance TCP connections across `app:9001` and `app:9002`. Four connections from app should reach both. Check it yourself: on lb, `for i in 1 2 3 4; do echo hi | timeout 2 nc 127.0.0.1 7000; done` answers echo1 and echo2.

> In the `stream {}` block at the top level of nginx.conf:
>
> ```
> stream {
>     upstream echo_tcp {
>         server app:9001;
>         server app:9002;
>     }
>     server {
>         listen 7000;
>         proxy_pass echo_tcp;
>     }
> }
> ```
>
> Note `proxy_pass echo_tcp;` with no `http://`: in stream there is no
> protocol, only bytes. Open 7000/tcp in the firewall too.

```hint
TCP balancing is a `stream {}` block, at the top level, not in http. On RHEL its module is a package (nginx-mod-stream); a file in stream.d needs an include in nginx.conf.
```

```check host=app
# why: connections to lb:7000 do not reach both TCP echoes (is the stream block loaded, and 7000 open?)
r=$(for i in 1 2 3 4; do
    timeout 5 bash -c 'exec 3<>/dev/tcp/lb/7000; echo ping >&3; read -r line <&3; echo "$line"' 2>/dev/null
done | sort -u)
printf '%s\n' "$r" | grep -qx 'echo1 ping' && printf '%s\n' "$r" | grep -qx 'echo2 ping'
```

```solution
mkdir -p /etc/nginx/stream.d
cat > /etc/nginx/stream.d/echo.conf <<'X'
upstream echo_tcp {
    server app:9001;
    server app:9002;
}
server {
    listen 7000;
    proxy_pass echo_tcp;
}
X
grep -q '^stream {' /etc/nginx/nginx.conf || printf '\nstream {\n    include /etc/nginx/stream.d/*.conf;\n}\n' >> /etc/nginx/nginx.conf
nginx -t -q && systemctl reload nginx
```

## UDP
On UDP port 7053, balance across `app:5301` and `app:5302`, expecting one answer per request. UDP has no connection, so NGINX must be told when an exchange is over. Check it yourself: on lb, `echo hi | timeout 2 nc -u 127.0.0.1 7053` answers udp1 or udp2.

> `listen 7053 udp;`, and `proxy_responses 1;` so NGINX stops waiting
> after one datagram comes back (DNS is the usual case).

```hint
`listen PORT udp;`, and tell NGINX how many answers to expect for each request (`proxy_responses`).
```

```check host=app
# why: UDP to lb:7053 does not reach both echoes
python3 - <<'X'
import socket, sys
seen = set()
for i in range(6):
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    s.settimeout(3)
    try:
        s.sendto(b"ping", ("lb", 7053))
        seen.add(s.recv(100).decode().strip())
    except OSError:
        pass
sys.exit(0 if seen == {"udp1 ping", "udp2 ping"} else 1)
X
```

```solution
cat > /etc/nginx/stream.d/echo-udp.conf <<'X'
upstream echo_udp {
    server app:5301;
    server app:5302;
}
server {
    listen 7053 udp;
    proxy_pass echo_udp;
    proxy_responses 1;
}
X
grep -q '^stream {' /etc/nginx/nginx.conf || printf '\nstream {\n    include /etc/nginx/stream.d/*.conf;\n}\n' >> /etc/nginx/nginx.conf
nginx -t -q && systemctl reload nginx
```
