---
title: Weights and algorithms
section: Load balancing
learn: weight, least_conn, ip_hash, hash consistent, random
lab: clean
---
# Weights and algorithms

lb is a load balancer already: the upstream `backend` (app1, app2, app3)
in `/etc/nginx/conf.d/lb.conf`, round robin. Change how it chooses.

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

> The methods in NGINX Open Source: round robin (the default, with
> `weight`); `least_conn` (fewest active connections, weights counted);
> `ip_hash` (the client's IPv4 /24 or whole IPv6 address picks the
> server); `hash KEY [consistent]` (any key: a URI, a cookie; consistent
> moves few keys when a server is added or removed); `random [two
> least_conn]` (two picked at random, the less busy one wins). Only one
> per upstream. least_time is NGINX Plus.

## Weights
Give app1 three times the share of app2 and app3 (weight 3, 1 and 1). Ten requests: six to app1.

```hint
A server's parameter for its share; the others default to 1.
```

```check host=app
# why: ten requests did not go 6, 2 and 2 to app1, app2 and app3
r=$(for i in $(seq 10); do curl -s --max-time 5 http://lb/; done | sort | uniq -c | awk '{ print $1 " " $NF }' | tr '\n' ' ')
[ "$r" = '6 app1 2 app2 2 app3 ' ]
```

```solution
sed -i 's|server app:8081;|server app:8081 weight=3;|' /etc/nginx/conf.d/lb.conf
nginx -t -q && systemctl reload nginx
```

## The least busy one
Switch the pool to least connections (keep the weights). Every request should still be answered.

> With least_conn a slow server collects fewer new requests: it holds its
> connections longer. Round robin would keep sending it its share.

```hint
The method goes first in the upstream block, as its own directive.
```

```check
# why: the pool does not use least_conn, or lb does not answer
nginx -T 2>/dev/null | grep -Eq '^[[:space:]]*least_conn;' &&
[ "$(curl -s -o /dev/null -w '%{http_code}' --max-time 5 -H 'Host: lb' http://127.0.0.1/)" = 200 ]
```

```solution
sed -i 's|^upstream backend {|upstream backend {\n    least_conn;|' /etc/nginx/conf.d/lb.conf
nginx -t -q && systemctl reload nginx
```

## The same client, the same server
Make each client always reach the same server, by its address. Ten requests from app should all reach one app.

> ip_hash is persistence without cookies: it breaks when many clients
> share an address (one office behind NAT lands on one server), and
> moves clients when the pool changes (mark a server `down` instead).

```hint
The method that hashes the client's address (its first three octets for IPv4). It replaces the one before.
```

```check host=app
# why: ten requests from app did not all reach the same app
nginx_ok=$(for i in $(seq 10); do curl -s --max-time 5 http://lb/; done | sort -u)
[ "$(printf '%s\n' "$nginx_ok" | wc -l)" = 1 ] && printf '%s' "$nginx_ok" | grep -q '^served by app'
```

```solution
sed -i 's|^    least_conn;|    ip_hash;|' /etc/nginx/conf.d/lb.conf
grep -q 'ip_hash;' /etc/nginx/conf.d/lb.conf || sed -i 's|^upstream backend {|upstream backend {\n    ip_hash;|' /etc/nginx/conf.d/lb.conf
nginx -t -q && systemctl reload nginx
```

## The same page, the same server
Instead of the client's address, choose by the request's URI, consistently (`hash $request_uri consistent`). `/a` should always reach one server.

```hint
`hash KEY` takes any variable, and one word that keeps keys in place when servers change.
```

```check host=app
# why: /a does not always reach one app, or different pages do not spread
a=$(for i in $(seq 6); do curl -s --max-time 5 http://lb/a; done | sort -u | wc -l)
spread=$(for i in $(seq 30); do curl -s --max-time 5 "http://lb/p$i"; done | sort -u | wc -l)
[ "$a" = 1 ] && [ "$spread" -ge 2 ]
```

```solution
sed -i 's|^    ip_hash;|    hash $request_uri consistent;|' /etc/nginx/conf.d/lb.conf
nginx -t -q && systemctl reload nginx
```
