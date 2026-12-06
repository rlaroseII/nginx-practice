---
exam: Configuration: Knowledge
count: 30
minutes: 40
pass: 70
lab: clean
host: lb
---
Practice for the Configuration: Knowledge exam: load balancing, caching,
web serving and reverse proxying. Mostly questions, with a few tasks on
lb (`s` opens a shell there; the tasks are graded at the end). lb starts
with NGINX running and the pool `backend` (app1-3) in conf.d/lb.conf.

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

## Where can an `upstream` block be defined? (Choose two.)
- [x] In the http context
- [x] In the stream context
- [ ] In a server context
- [ ] In a location context

> upstream is in http (HTTP balancing) or stream (TCP/UDP balancing).

## Which load balancing method does NGINX use when none is set?
- [ ] least_conn
- [ ] ip_hash
- [x] Round robin, weighted
- [ ] random

> Round robin, honouring `weight=` (default 1).

## A pool has `server a weight=3; server b; server c;`. Out of 10 requests, how many go to a?
- [ ] 3
- [ ] 5
- [x] 6
- [ ] 10

> Weights 3:1:1 give a three fifths of the requests: 6 of 10.

## Which method sends each request to the server with the fewest active connections?
- [x] least_conn
- [ ] ip_hash
- [ ] hash $remote_addr
- [ ] least_time

> least_conn, weights counted. least_time (by response time) is NGINX
> Plus.

## What does `ip_hash` use from an IPv4 client address?
- [ ] The whole address
- [x] The first three octets
- [ ] The last octet
- [ ] The port

> The first three octets (a /24) for IPv4, the whole address for IPv6:
> clients in one /24 land on one server.

## What does `consistent` add to `hash $request_uri consistent;`?
- [ ] It caches the hash
- [x] Ketama consistent hashing: adding or removing a server moves only a few keys
- [ ] It makes the hash case-insensitive
- [ ] It sends a key to two servers

> Without `consistent`, changing the pool remaps most keys.

## Which parameter takes a server out of the pool for maintenance while keeping ip_hash's mapping for the others?
- [ ] backup
- [x] down
- [ ] max_fails=0
- [ ] weight=0

> `down`; deleting the line would remap clients. weight=0 is not valid.

## What do `max_fails=3 fail_timeout=30s` do?
- [x] Three failures within 30 s mark the server unavailable for 30 s
- [ ] The server is retried 3 times every 30 s
- [ ] A request waits 30 s, then fails over after 3 tries
- [ ] The server is removed from the configuration

> fail_timeout is both the window for counting failures and how long the
> server is then left out. Defaults: max_fails=1, fail_timeout=10s.

## When does a `backup` server get requests?
- [ ] Every tenth request
- [x] Only when the primary servers are unavailable
- [ ] When a primary is slow
- [ ] Only after a reload

> backup cannot be used with hash, ip_hash or random.

## By default, after which failures does NGINX try the next server in the pool?
- [x] A connection error or a timeout
- [ ] Any 5xx answer
- [ ] Any 4xx or 5xx answer
- [ ] None: it returns the error

> `proxy_next_upstream error timeout;` is the default. Add http_502,
> http_503 or http_504 to retry on those answers. Non-idempotent requests
> (POST) are not retried unless `non_idempotent` is added.

## A pool's three servers are all unavailable. What does the client get?
- [ ] A cached copy, always
- [x] 502 Bad Gateway
- [ ] 404 Not Found
- [ ] The connection hangs until one returns

> 502 when no server could answer (504 when one timed out).

## Which is true of passive health checks in NGINX Open Source?
- [x] A server is judged only by how real requests to it go
- [ ] NGINX probes each server every 5 seconds
- [ ] They need the health_check directive
- [ ] They are off unless max_fails is set

> Open Source learns from real traffic (max_fails, fail_timeout); active
> checks are NGINX Plus.

## What does `mirror /mirror;` do in a location?
- [ ] Sends half the traffic to another pool
- [x] Sends a copy of each request to the /mirror location; its answers are ignored
- [ ] Caches the answer twice
- [ ] Replicates the configuration to another server

> Used to test a new backend on real traffic. The mirror location is
> usually `internal` and proxies elsewhere.

## Which block load balances TCP traffic (a database, say)?
- [ ] A location with proxy_pass tcp://
- [x] A server in stream {} with proxy_pass to a stream upstream
- [ ] An http upstream with `tcp` on each server
- [ ] NGINX cannot balance TCP

> stream { upstream db { server a:5432; } server { listen 5432;
> proxy_pass db; } }. For UDP: `listen 53 udp;`.

## For HTTP keepalive connections to upstreams, what is needed besides `keepalive 16;` in the upstream? (Choose two.)
- [x] proxy_http_version 1.1;
- [x] proxy_set_header Connection "";
- [ ] keepalive_timeout 0;
- [ ] proxy_buffering off;

> NGINX speaks HTTP/1.0 to upstreams and sends `Connection: close`
> unless told otherwise.

## Which directive defines where a cache is stored and its keys zone?
- [ ] proxy_cache
- [x] proxy_cache_path
- [ ] proxy_store
- [ ] proxy_cache_key

> proxy_cache_path (http context) defines it; proxy_cache NAME uses it.

## What is the default cache key?
- [ ] $request_uri
- [ ] $host$uri
- [x] $scheme$proxy_host$request_uri
- [ ] $remote_addr$request_uri

> Change it with proxy_cache_key, e.g. to add $http_accept_language.

## `proxy_cache_valid 10m;` with no status codes caches which answers?
- [ ] Every answer
- [x] 200, 301 and 302
- [ ] Only 200
- [ ] Only errors

> Name codes to cache others: `proxy_cache_valid 404 1m;`.

## The backend sends `Cache-Control: max-age=60`, and the location has `proxy_cache_valid 200 10m;`. How long is a 200 cached?
- [x] 60 seconds: the backend's headers come first
- [ ] 10 minutes
- [ ] Not at all
- [ ] 70 seconds

> X-Accel-Expires, then Expires and Cache-Control from the backend win
> over proxy_cache_valid, unless `proxy_ignore_headers` says otherwise.

## Which answers does NGINX not cache by default? (Choose two.)
- [x] Answers that set a cookie (Set-Cookie)
- [x] Answers with Cache-Control: private or no-store
- [ ] 200 answers to GET
- [ ] Answers without a Content-Length

> Also answers to methods other than GET and HEAD (proxy_cache_methods).

## What is the difference between `proxy_cache_bypass` and `proxy_no_cache`?
- [x] bypass: do not answer from the cache; no_cache: do not store the answer
- [ ] They are the same directive
- [ ] bypass: do not store; no_cache: do not answer from the cache
- [ ] bypass works only for POST

> Use both to keep a request away from the cache entirely.

## Which variable says whether an answer came from the cache?
- [ ] $cache_hit
- [x] $upstream_cache_status
- [ ] $proxy_cache
- [ ] $request_cached

> HIT, MISS, EXPIRED, STALE, UPDATING, REVALIDATED, BYPASS.

## How does NGINX choose the server block for a request? (Choose two.)
- [x] By the address and port in `listen` first
- [x] Then by matching the Host header against server_name
- [ ] By the order of the files on disk only
- [ ] By the client's IP address

> No server_name match: the default server for that address and port.

## Which server_name match wins first?
- [x] An exact name
- [ ] The longest wildcard starting with *
- [ ] The first regular expression
- [ ] The default server

> Exact, then the longest leading wildcard (*.example.com), then the
> longest trailing (www.example.*), then the first regex in order.

## Requests for /static/app.css. Which location answers: `location /static/ {...}` or `location ~ \.css$ {...}`?
- [ ] /static/, the longer prefix
- [x] ~ \.css$, because a matching regex beats a plain prefix
- [ ] Whichever is written first
- [ ] Neither: NGINX returns 404

> Make the prefix win with `location ^~ /static/`.

## `location /i/ { alias /data/w3/images/; }` and a request for /i/top.gif. Which file?
- [ ] /data/w3/images/i/top.gif
- [x] /data/w3/images/top.gif
- [ ] /i/top.gif under the server's root
- [ ] /data/w3/top.gif

> alias replaces the location's part; `root /data/w3;` would append the
> whole URI: /data/w3/i/top.gif.

## What does `try_files $uri $uri/ /index.php?$args;` do?
- [x] Serves the file, else the folder, else passes to /index.php
- [ ] Tries three backends in turn
- [ ] Returns 404 if $uri is missing
- [ ] Redirects the client to /index.php

> The last parameter is an internal redirect (or `=404`).

## `proxy_pass http://app:8081/v2/;` in `location /api/`. A request for /api/users goes to which URI?
- [ ] /api/users
- [x] /v2/users
- [ ] /v2/api/users
- [ ] /users

> With a URI in proxy_pass, the matched location part is replaced. With
> none (`proxy_pass http://app:8081;`) the original URI passes as is.

## Which headers does NGINX send to the upstream by default instead of the client's? (Choose two.)
- [x] Host: $proxy_host
- [x] Connection: close
- [ ] X-Forwarded-For: the client's address
- [ ] X-Real-IP: the client's address

> Set `proxy_set_header Host $host;` to pass the client's Host;
> X-Real-IP and X-Forwarded-For are only sent if you set them.

## What does `$proxy_add_x_forwarded_for` hold?
- [ ] The client's address only
- [x] The incoming X-Forwarded-For with the client's address added
- [ ] The upstream's address
- [ ] NGINX's own address

> So each proxy on the way adds the address it received from.

## Which change makes the backend's answers reach the client without NGINX holding them first?
- [x] proxy_buffering off;
- [ ] proxy_cache off;
- [ ] proxy_http_version 1.1;
- [ ] keepalive 0;

> Buffering is on by default: NGINX reads the answer as fast as the
> backend sends and frees it, then feeds the slow client.

## Task: weighted. Make `weights.lab.example` balance across app1 (`app:8081`) with weight 3 and app2 (`app:8082`) with weight 1, in its own file in conf.d.

```check host=app
r=$(for i in $(seq 8); do curl -s --max-time 5 -H 'Host: weights.lab.example' http://lb/; done | sort | uniq -c | awk '{ print $1 " " $NF }' | tr '\n' ' ')
[ "$r" = '6 app1 2 app2 ' ]
```

```solution
cat > /etc/nginx/conf.d/weights.conf <<'X'
upstream weighted {
    server app:8081 weight=3;
    server app:8082;
}
server {
    listen 80;
    server_name weights.lab.example;
    location / {
        proxy_pass http://weighted;
    }
}
X
nginx -t -q && systemctl reload nginx
```

## Task: a cache. Make `cache.lab.example` proxy to `app:8083` and cache in `/var/cache/nginx/quiz` (zone `quiz`), adding `X-Cache-Status`; a second request for `/cacheable` is a HIT.

```check host=app
curl -s -o /dev/null --max-time 5 -H 'Host: cache.lab.example' http://lb/cacheable
curl -s -D - -o /dev/null --max-time 5 -H 'Host: cache.lab.example' http://lb/cacheable | grep -qi '^X-Cache-Status: HIT'
```

```solution
cat > /etc/nginx/conf.d/cache.conf <<'X'
proxy_cache_path /var/cache/nginx/quiz levels=1:2 keys_zone=quiz:10m max_size=50m inactive=10m;
server {
    listen 80;
    server_name cache.lab.example;
    location / {
        proxy_cache quiz;
        add_header X-Cache-Status $upstream_cache_status always;
        proxy_pass http://app:8083;
    }
}
X
nginx -t -q && systemctl reload nginx
```

## Task: the client's Host. Make `fwd.lab.example` proxy to `app:8082`, passing the client's Host header and its address as X-Real-IP (app's `/headers` shows them).

```check host=app
h=$(curl -s --max-time 5 -H 'Host: fwd.lab.example' http://lb/headers)
r=$(for i in 1 2 3; do curl -s --max-time 5 -H 'Host: fwd.lab.example' http://lb/; done | sort -u)
[ "$r" = 'served by app2' ] &&
printf '%s\n' "$h" | grep -qi '^host: fwd.lab.example$' && printf '%s\n' "$h" | grep -qi '^x-real-ip: [0-9]'
```

```solution
cat > /etc/nginx/conf.d/fwd.conf <<'X'
server {
    listen 80;
    server_name fwd.lab.example;
    location / {
        proxy_pass http://app:8082;
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
    }
}
X
nginx -t -q && systemctl reload nginx
```

## Task: a backup. Make `ha.lab.example` proxy to an upstream of `app:8081`, with `app:8084` as a backup; with app1 up, nothing reaches app4.

```check
nginx -T 2>/dev/null | grep -Eq '^[[:space:]]*server[[:space:]]+app:8084[[:space:]]+backup;' &&
r=$(for i in $(seq 4); do curl -s --max-time 5 -H 'Host: ha.lab.example' http://127.0.0.1/; done | sort -u) &&
[ "$r" = 'served by app1' ]
```

```solution
cat > /etc/nginx/conf.d/ha.conf <<'X'
upstream ha {
    server app:8081;
    server app:8084 backup;
}
server {
    listen 80;
    server_name ha.lab.example;
    location / {
        proxy_pass http://ha;
    }
}
X
nginx -t -q && systemctl reload nginx
```
