---
title: Logging
section: Logging
learn: log_format, access_log per server, error_log and its levels, upstream variables
lab: clean
---
# Logging

The pool `backend` is ready behind lb. The default access log says who
asked for what; an operator of a load balancer also needs to know which
backend answered, and how long each part took. In this lesson: a log
format of your own, a separate error log for one site, and finding the
slow requests in it.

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
Define the log format `lb` as `$remote_addr $status $request_time $upstream_addr $upstream_response_time "$request"`, and log lb's server with it to `/var/log/nginx/lb-access.log`. Check it yourself: after a request, `tail -1 /var/log/nginx/lb-access.log` shows the backend's address and two times.

> `log_format` belongs in http (a conf.d file is inside http):
>
> ```
> log_format lb '$remote_addr $status $request_time $upstream_addr '
>               '$upstream_response_time "$request"';
> ```
>
> and in lb's server: `access_log /var/log/nginx/lb-access.log lb;`. A
> server with its own access_log stops writing to the main one.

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
Give lb's server its own error log, `/var/log/nginx/lb-error.log`, at the level `warn`. Separate logs make one site's problems easier to find. Check it yourself: `nginx -T | grep lb-error` shows the line, and the file exists after the reload.

> `error_log /var/log/nginx/lb-error.log warn;` in the server block. The
> level is the least severe that is logged: warn logs warn, error, crit,
> alert and emerg, but not notice or info.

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
Send a few requests through lb to `/slow?s=2` (on lb: `curl -H 'Host: lb' 'http://127.0.0.1/slow?s=2'`), then read lb-access.log: `$request_time` and `$upstream_response_time` say how long, `$upstream_addr` which backend. `awk '$3 > 1' /var/log/nginx/lb-access.log` lists the slow ones. Then press `Enter`.

> $request_time is the whole request as the client saw it;
> $upstream_response_time only the backend's part. A big difference
> points at the client or NGINX, not the backend. Several backends tried
> for one request show as a list: `10.0.0.1:80, 10.0.0.2:80`.
