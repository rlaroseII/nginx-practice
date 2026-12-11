---
title: Shared memory, keepalives and mirroring
section: Load balancing
learn: zone, keepalive to upstreams, proxy_http_version, mirror
lab: clean
---
# Shared memory, keepalives and mirroring

The pool `backend` is ready in `/etc/nginx/conf.d/lb.conf`. Three
improvements a busy load balancer needs: share the pool's state between
all worker processes, reuse connections to the backends instead of opening
a new one for every request, and copy live traffic to a test server
without the clients knowing.

```setup
set -e
firewall-cmd -q --permanent --add-service=http
firewall-cmd -q --reload
setsebool -P httpd_can_network_connect on
mkdir -p /var/cache/nginx
semanage fcontext -a -t httpd_cache_t '/var/cache/nginx(/.*)?' 2>/dev/null || true
restorecon -R /var/cache/nginx
cat > /etc/nginx/conf.d/lb.conf <<'X'
upstream backend {
    server app:8081;
    server app:8082;
    server app:8083;
}
server {
    listen 80;
    server_name lb lb.lab.example;
    location / {
        proxy_pass http://backend;
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
    }
}
X
systemctl enable -q --now nginx
systemctl reload nginx
# (the backends may still be down from an earlier lesson: wait for them)
for i in $(seq 45); do
    curl -fs -o /dev/null http://app:8081/ && curl -fs -o /dev/null http://app:8082/ &&
        curl -fs -o /dev/null http://app:8083/ && break
    sleep 2
done
```

## A shared memory zone
Give the upstream a shared memory zone: `zone backend 64k;`. Without it, each worker process keeps its own view of the pool. Check it yourself: `nginx -T | grep 'zone backend'` and `nginx -t` passes.

> Each worker is its own process. Without a zone, each keeps its own
> round-robin position and its own count of failures, so with four
> workers a server can fail four times as often before every worker stops
> using it. A zone puts that state in memory all workers share. The same
> reason is behind keys_zone (cache), limit_req_zone and limit_conn_zone:
> state that must be the same for every worker lives in a zone.

```hint
`zone NAME SIZE;` inside the upstream lets every worker share its state.
```

```check
# why: the upstream backend has no zone
nginx -T 2>/dev/null | grep -Eq '^[[:space:]]*zone[[:space:]]+backend[[:space:]]+[0-9]+[kKmM];'
```

```solution
sed -i 's|^upstream backend {|upstream backend {\n    zone backend 64k;|' /etc/nginx/conf.d/lb.conf
nginx -t -q && systemctl reload nginx
```

## Keep the connections open
Keep up to 8 idle connections to the backends open for reuse. Opening a TCP connection per request costs time and ports. The backends' `/headers` shows lb's source port: requests 1 and 4 (both to app1) should come from the same port. Check it yourself: request `/headers` four times and compare the ports.

> `keepalive 8;` in the upstream is only half of it: NGINX speaks HTTP/1.0
> to backends and closes each connection unless the location also has
> `proxy_http_version 1.1;` and `proxy_set_header Connection "";`.

```hint
`keepalive N;` in the upstream, and two things in the location: HTTP/1.1 to the backend and an empty Connection header.
```

```check host=app
# why: lb does not reuse its connections to the backends (requests 1 and 4 came from different ports)
p=$(for i in 1 2 3 4; do curl -s --max-time 5 http://lb/headers | grep '^peer:'; done)
[ "$(printf '%s\n' "$p" | sed -n 1p)" = "$(printf '%s\n' "$p" | sed -n 4p)" ] &&
[ -n "$(printf '%s\n' "$p" | sed -n 1p)" ]
```

```solution
sed -i 's|^    zone backend 64k;|    zone backend 64k;\n    keepalive 8;|' /etc/nginx/conf.d/lb.conf
grep -q 'keepalive 8;' /etc/nginx/conf.d/lb.conf || sed -i 's|^upstream backend {|upstream backend {\n    keepalive 8;|' /etc/nginx/conf.d/lb.conf
sed -i 's|^        proxy_pass http://backend;|        proxy_pass http://backend;\n        proxy_http_version 1.1;\n        proxy_set_header Connection "";|' /etc/nginx/conf.d/lb.conf
nginx -t -q && systemctl reload nginx
```

## A copy of every request
Send a copy of every request to `app:8085`, the mirror, whose answers are thrown away; the clients see only the real backend's answers. Mirroring lets you try a new version on real traffic. Check it yourself: `curl http://app:8085/_admin/count` grows by one for each request to lb.

> `mirror /mirror;` in the location, and an `internal` location
> `/mirror` that proxies to the mirror with the original URI. The client
> waits only for the real answer. Used to try a new version on real
> traffic.
>
> A trap: `proxy_pass http://app:8085$request_uri;` fails ("no resolver
> defined"): with a variable in proxy_pass, NGINX looks the name up when
> the request comes, which needs a `resolver`, unless the name is an
> upstream group. Make `upstream mirror { server app:8085; }` and
> `proxy_pass http://mirror$request_uri;`.

```hint
`mirror URI;` in the location sends a copy to another (internal) location, which proxies to the mirror.
```

```check host=app
# why: the mirror on app:8085 is not getting a copy of each request
a=$(curl -s --max-time 5 http://app:8085/_admin/count)
for i in 1 2 3 4 5; do curl -s -o /dev/null --max-time 5 http://lb/; done
sleep 1
b=$(curl -s --max-time 5 http://app:8085/_admin/count)
[ -n "$a" ] && [ -n "$b" ] && [ $((b - a)) -ge 5 ]
```

```solution
sed -i 's|^        proxy_pass http://backend;|        mirror /mirror;\n        proxy_pass http://backend;|' /etc/nginx/conf.d/lb.conf
sed -i 's|^upstream backend {|upstream mirror {\n    server app:8085;\n}\n\nupstream backend {|' /etc/nginx/conf.d/lb.conf
sed -i 's|^    location / {|    location = /mirror {\n        internal;\n        proxy_pass http://mirror$request_uri;\n    }\n\n    location / {|' /etc/nginx/conf.d/lb.conf
nginx -t -q && systemctl reload nginx
```
