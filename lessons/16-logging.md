---
title: Logging
section: Logging
learn: log_format, access_log per server, error_log and its levels, upstream variables
lab: clean
---
# Logging

The pool `backend` is ready behind lb. Log what an operator of a load
balancer needs: which backend answered, and how long it took.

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

> The access log has a line per request, in a `log_format` (defined in
> http; RHEL's nginx.conf defines `main`). `access_log PATH FORMAT;` can be
> set per server or location. The error log is for NGINX's own problems,
> with a level: debug, info, notice, warn, error, crit, alert, emerg; a
> level logs itself and everything more severe. Both under
> /var/log/nginx by default.

## Which backend, how fast
Define the log format `lb`: `$remote_addr $status $request_time $upstream_addr $upstream_response_time "$request"`, and log lb's server with it to `/var/log/nginx/lb-access.log`.

```hint
`log_format NAME '...';` goes in http; `access_log PATH NAME;` in the server uses it.
```

```check
# why: the last line of lb-access.log is not in the lb format
curl -s -o /dev/null --max-time 5 -H 'Host: lb' http://127.0.0.1/
sleep 0.5
tail -n 1 /var/log/nginx/lb-access.log | grep -Eq '^[0-9a-f.:]+ 200 [0-9.]+ [0-9.]+:808[123] [0-9.]+ "GET / HTTP/1\.[01]"$'
```

```solution
sed -i "s|^upstream backend {|log_format lb '\$remote_addr \$status \$request_time \$upstream_addr \$upstream_response_time \"\$request\"';\n\nupstream backend {|" /etc/nginx/conf.d/lb.conf
sed -i 's|^    server_name lb lb.lab.example;|    server_name lb lb.lab.example;\n    access_log /var/log/nginx/lb-access.log lb;|' /etc/nginx/conf.d/lb.conf
nginx -t -q && systemctl reload nginx
```

## Its own error log
Give lb's server its own error log, `/var/log/nginx/lb-error.log`, at level `warn`.

```hint
`error_log PATH LEVEL;` works in a server block too.
```

```check
# why: lb's server has no error_log /var/log/nginx/lb-error.log at warn, or the file was not made (reloaded?)
nginx -T 2>/dev/null | grep -Eq '^[[:space:]]*error_log[[:space:]]+/var/log/nginx/lb-error\.log[[:space:]]+warn;' &&
[ -f /var/log/nginx/lb-error.log ]
```

```solution
sed -i 's|^    access_log /var/log/nginx/lb-access.log lb;|    access_log /var/log/nginx/lb-access.log lb;\n    error_log /var/log/nginx/lb-error.log warn;|' /etc/nginx/conf.d/lb.conf
nginx -t -q && systemctl reload nginx
```

## Find the slow one
Send a few requests through lb to `/slow?s=2` (from lb: `curl -H 'Host: lb' http://127.0.0.1/slow?s=2`), then read lb-access.log: `$request_time` and `$upstream_response_time` say how long, `$upstream_addr` who. `awk '$3 > 1' /var/log/nginx/lb-access.log` lists the slow ones. Then `Enter`.

> $request_time is the whole request as the client saw it;
> $upstream_response_time only the backend's part. A big difference
> points at the client or NGINX, not the backend. Several backends tried
> for one request show as a list: `10.0.0.1:80, 10.0.0.2:80`.
