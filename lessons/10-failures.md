---
title: When a server fails
section: Load balancing
learn: max_fails, fail_timeout, backup, proxy_next_upstream, passive health checks
lab: clean
---
# When a server fails

The pool `backend` (app1, app2, app3) is ready in
`/etc/nginx/conf.d/lb.conf`. Now servers fail on purpose: `curl
'http://app:8082/_admin/down?s=60'` (run on lb) makes app2 stop listening
for 60 seconds. The point of a pool is that clients never notice. In this
lesson: tune how quickly NGINX gives up on a failing server, watch it
route around one, and add a backup for when they all fail.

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

> When a request to a server fails (it refuses, times out, or with
> `proxy_next_upstream` set, answers 502/503/504), NGINX tries the next
> server, and the client never sees the error. `max_fails` failures within
> `fail_timeout` (1 and 10s by default) mark the server unavailable for
> `fail_timeout`; then one real request tries it again. These are passive
> checks: NGINX Open Source learns only from real traffic.

## Fail faster, forgive slower
For each server in the pool, set it to be considered unavailable after 2 failures within 30 seconds: `max_fails=2 fail_timeout=30s`. The defaults (1 failure, 10 seconds) can be too twitchy or too slow for a given service. Check it yourself: `nginx -T | grep max_fails` shows the setting on all three lines.

> Both are parameters on each `server` line:
>
> ```
> server app:8081 max_fails=2 fail_timeout=30s;
> ```
>
> `fail_timeout` does two jobs: the window in which failures are
> counted, and how long the server is then left out. `max_fails=0` turns
> the counting off for a server.

```hint
Two server parameters: how many failures, and the window (which is also how long it is then left out).
```

```check
# why: not all three servers have max_fails=2 and fail_timeout=30s
[ "$(nginx -T 2>/dev/null | grep -Ec 'server app:808[123].*max_fails=2.*fail_timeout=30s')" = 3 ]
```

```solution
sed -i -E 's|server (app:808[123]);|server \1 max_fails=2 fail_timeout=30s;|' /etc/nginx/conf.d/lb.conf
nginx -t -q && systemctl reload nginx
```

## Nobody notices
Take app2 down for 60 seconds (`curl 'http://app:8082/_admin/down?s=60'` on lb), then send requests from lb: every one is answered, by app1 or app3. Meanwhile, watch `/var/log/nginx/error.log`: "connect() failed ... while connecting to upstream" shows NGINX moving on. Then press `Enter`.

> The client got its answer; the log shows NGINX moving on. With
> `max_fails=2`, after two such failures app2 gets nothing for 30 s.

## A backup
Add `app:8084` (app4) to the pool as a `backup` server: it gets traffic only when all the others are unavailable. With all three up, nothing goes to app4. A backup can be a "sorry" page or a small spare. Check it yourself: ten requests never name app4.

> `server app:8084 backup;`. A backup cannot be used with the hash,
> ip_hash or random methods, which have their own ways of handling a
> missing server.

```hint
One server parameter makes a server wait until all the others are unavailable. It cannot be used with hash methods.
```

```check
# why: app4 is not in the pool as backup, or it gets requests while the others are up
nginx -T 2>/dev/null | grep -Eq '^[[:space:]]*server[[:space:]]+app:8084[[:space:]]+backup;' || exit 1
r=$(for i in $(seq 9); do curl -s --max-time 5 -H 'Host: lb' http://127.0.0.1/; done)
! printf '%s\n' "$r" | grep -q app4 && [ "$(printf '%s\n' "$r" | grep -c 'served by')" = 9 ]
```

```solution
sed -i -E 's|^(    server app:8083[^;]*;)$|\1\n    server app:8084 backup;|' /etc/nginx/conf.d/lb.conf
nginx -t -q && systemctl reload nginx
```

## All of them down
Take app1, app2 and app3 down for 60 seconds (three `curl`s on lb, to ports 8081, 8082 and 8083), then send requests: they should be answered by app4. Check it yourself: within the 60 seconds, `curl -s -H 'Host: lb' http://127.0.0.1/` names app4.

> When every primary server is marked unavailable, NGINX turns to the
> backups. When the primaries recover, traffic returns to them. If there
> were no backup, clients would get 502 Bad Gateway.

```hint
The backends' `/_admin/down?s=N` stops one for N seconds. curl each of the three ports from lb.
```

```check host=app
# why: requests are not answered by app4 (are app1 to app3 down?)
curl -s --max-time 10 http://lb/ | grep -qx 'served by app4'
```

```solution
for p in 8081 8082 8083; do curl -s "http://app:$p/_admin/down?s=60" >/dev/null; done
sleep 1
```
