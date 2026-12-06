---
title: A content cache
section: Caching
learn: proxy_cache_path, keys_zone, proxy_cache, proxy_cache_valid, $upstream_cache_status, bypass
lab: clean
---
# A content cache

The pool `backend` is ready behind lb. Make lb keep copies of what the
backends send, so repeat requests never reach them. `/cacheable` answers
with the time, and says it may be cached for 60 seconds.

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

> RHEL's nginx package does not make `/var/cache/nginx` (NGINX's own
> packages do): here it has been made for you, labelled `httpd_cache_t`
> so that SELinux lets the workers write there. NGINX makes the folder
> named in `proxy_cache_path` itself, but not the ones above it.
>
> `proxy_cache_path` (in http) says where the cache lives on disk, its
> shared memory zone of keys (`keys_zone=NAME:10m`, about 8000 keys per
> MB), how big it may grow (`max_size`) and how long unused items stay
> (`inactive`). `proxy_cache NAME;` in a location uses it. What is cached
> and for how long: the backend's Cache-Control/Expires first, else
> `proxy_cache_valid`. By default only GET and HEAD, and not responses
> that set cookies. The key is `$scheme$proxy_host$request_uri` unless
> `proxy_cache_key` says otherwise.

## Cache it
Make a cache in `/var/cache/nginx/lab` with the zone `lab` (10 MB of keys, at most 100 MB on disk). Use it for everything under `/`, and add the header `X-Cache-Status: $upstream_cache_status`. Two requests for `/cacheable` should get the same answer, the second a `HIT`.

```hint
`proxy_cache_path` (in http) makes the cache and its keys zone; `proxy_cache NAME;` in a location uses it. `$upstream_cache_status` says HIT or MISS.
```

```check host=app
# why: a second request for /cacheable is not a HIT from the cache
a=$(curl -s --max-time 5 http://lb/cacheable)
h=$(curl -s -D - --max-time 5 http://lb/cacheable)
[ -n "$a" ] && printf '%s' "$h" | grep -qF "$a" && printf '%s' "$h" | grep -qi '^X-Cache-Status: HIT'
```

```solution
sed -i 's|^upstream backend {|proxy_cache_path /var/cache/nginx/lab levels=1:2 keys_zone=lab:10m max_size=100m inactive=10m;\n\nupstream backend {|' /etc/nginx/conf.d/lb.conf
sed -i 's|^        proxy_pass http://backend;|        proxy_cache lab;\n        add_header X-Cache-Status $upstream_cache_status always;\n        proxy_pass http://backend;|' /etc/nginx/conf.d/lb.conf
nginx -t -q && systemctl reload nginx
```

## A default lifetime
Responses that say nothing about caching (like `/`) should be cached for 10 seconds when they are 200s. Two requests for `/` within 10 seconds: the second a `HIT`.

```hint
`proxy_cache_valid` gives a lifetime by status code, for answers that do not say themselves.
```

```check host=app
# why: a second request for / within 10 seconds is not a HIT
curl -s -o /dev/null --max-time 5 http://lb/
curl -s -D - -o /dev/null --max-time 5 http://lb/ | grep -qi '^X-Cache-Status: HIT'
```

```solution
sed -i 's|^        proxy_cache lab;|        proxy_cache lab;\n        proxy_cache_valid 200 10s;|' /etc/nginx/conf.d/lb.conf
nginx -t -q && systemctl reload nginx
```

## Never cache the API
Requests under `/api/` must always reach a backend: never served from the cache, never stored.

> A location without proxy_cache does it; inside a cached location,
> `proxy_cache_bypass` (do not answer from the cache) and
> `proxy_no_cache` (do not store) take conditions.

```hint
Either a location for `/api/` without `proxy_cache`, or the two directives that skip the cache (`proxy_cache_bypass`, `proxy_no_cache`).
```

```check host=app
# why: /api/ was served from the cache, or does not answer 200
for i in 1 2 3; do curl -s -D - -o /dev/null --max-time 5 http://lb/api/x; done | grep -qi '^X-Cache-Status: HIT' && exit 1
[ "$(curl -s -o /dev/null -w '%{http_code}' --max-time 5 http://lb/api/x)" = 200 ]
```

```solution
sed -i 's|^    location / {|    location /api/ {\n        proxy_pass http://backend;\n        proxy_set_header Host $host;\n    }\n\n    location / {|' /etc/nginx/conf.d/lb.conf
nginx -t -q && systemctl reload nginx
```
