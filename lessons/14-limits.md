---
title: Rate, connection and bandwidth limits
section: Traffic control
learn: limit_req_zone, burst, nodelay, limit_conn, limit_rate, status codes
lab: clean
---
# Rate, connection and bandwidth limits

The pool `backend` is ready behind lb. Protect it: a cap on requests per
second per client, on connections at once, and on download speed.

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
head -c 200000 /dev/urandom > /usr/share/nginx/html/big.bin
```

> Rate limiting (limit_req) counts requests over time, per key, with a
> leaky bucket: `rate=1r/s` lets one through per second, `burst=N` queues
> up to N more (or with `nodelay` lets them through at once but still
> counts them), and the rest are rejected (503, or `limit_req_status`).
> Connection limiting (limit_conn) counts requests in progress at once.
> Throttling (limit_rate) slows a response down instead of refusing it.
> The counters live in shared memory zones (`limit_req_zone`,
> `limit_conn_zone`, in http), keyed by `$binary_remote_addr` per client.

## Requests per second
Under `/api/`, allow each client 1 request per second with a burst of 3 (`nodelay`), and refuse the rest with `429`. Ten quick requests from app: some 200, the rest 429.

```hint
`limit_req_zone` (in http: a key, a zone, a rate) and `limit_req` in the location (zone, burst, nodelay). Another directive sets the refusal's status.
```

```check host=app
# why: ten quick /api/ requests did not get some 200s and the rest 429
r=$(for i in $(seq 10); do curl -s -o /dev/null -w '%{http_code}\n' --max-time 5 http://lb/api/x; done | sort | uniq -c | awk '{ print $2 }' | tr '\n' ' ')
[ "$r" = '200 429 ' ]
```

```solution
sed -i 's|^upstream backend {|limit_req_zone $binary_remote_addr zone=api:10m rate=1r/s;\n\nupstream backend {|' /etc/nginx/conf.d/lb.conf
sed -i 's|^    location / {|    location /api/ {\n        limit_req zone=api burst=3 nodelay;\n        limit_req_status 429;\n        proxy_pass http://backend;\n    }\n\n    location / {|' /etc/nginx/conf.d/lb.conf
nginx -t -q && systemctl reload nginx
```

## One at a time
Under `/slow`, allow each client one request in progress at a time, and refuse others with `429`. Two at once from app: one 200, one 429.

```hint
Connections, not requests: `limit_conn_zone` and `limit_conn`, with the same kind of status directive.
```

```check host=app
# why: two /slow requests at once did not get one 200 and one 429
a=$(mktemp); b=$(mktemp)
curl -s -o /dev/null -w '%{http_code}' --max-time 10 'http://lb/slow?s=3' > "$a" &
sleep 0.5
curl -s -o /dev/null -w '%{http_code}' --max-time 10 'http://lb/slow?s=3' > "$b"
wait
r="$(cat "$a") $(cat "$b")"
rm -f "$a" "$b"
[ "$r" = '200 429' ]
```

```solution
sed -i 's|^upstream backend {|limit_conn_zone $binary_remote_addr zone=perip:10m;\n\nupstream backend {|' /etc/nginx/conf.d/lb.conf
sed -i 's|^    location / {|    location /slow {\n        limit_conn perip 1;\n        limit_conn_status 429;\n        proxy_pass http://backend;\n    }\n\n    location / {|' /etc/nginx/conf.d/lb.conf
nginx -t -q && systemctl reload nginx
```

## Slower downloads
`/big.bin` (200 KB, served by lb itself from /usr/share/nginx/html) should download at no more than 50 KB/s: about 4 seconds.

> `location = /big.bin { root /usr/share/nginx/html; limit_rate 50k; }`.
> limit_rate is per connection; `limit_rate_after 100k` would send the
> first 100 KB at full speed.

```hint
`limit_rate` caps bytes per second per connection; give the file a location of its own, served from lb's root.
```

```check host=app
# why: /big.bin did not download fully, or came faster than about 50 KB/s
t=$(curl -s -o /dev/null -w '%{time_total}' --max-time 20 http://lb/big.bin)
s=$(curl -s -o /dev/null -w '%{size_download}' --max-time 20 http://lb/big.bin)
[ "$s" = 200000 ] && awk -v t="$t" 'BEGIN { exit !(t >= 3) }'
```

```solution
sed -i 's|^    location / {|    location = /big.bin {\n        root /usr/share/nginx/html;\n        limit_rate 50k;\n    }\n\n    location / {|' /etc/nginx/conf.d/lb.conf
nginx -t -q && systemctl reload nginx
```
