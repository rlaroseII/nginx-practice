---
title: A reverse proxy
section: Reverse proxy
learn: proxy_pass, a 502 and SELinux, proxy_set_header, add_header, $upstream_addr
lab: clean
---
# A reverse proxy

A reverse proxy stands in front of an application: clients ask lb, lb asks
the backend (here app1, on app's port 8081) and passes the answer back.
Clients never talk to the backend, and the backend never sees the client,
unless NGINX tells it who the client was. In this lesson: proxy to app1,
get past SELinux, and pass the client's details on in both directions.

```setup
set -e
firewall-cmd -q --permanent --add-service=http
firewall-cmd -q --reload
systemctl enable -q --now nginx
```

## Proxy to app1
Make the name `proxy.lab.example` pass every request to `http://app:8081`. From app, `curl -H 'Host: proxy.lab.example' http://lb/` should say `served by app1`. Expect a 502 Bad Gateway on the first try: finding out why is part of the step. Check it yourself: `curl -H 'Host: proxy.lab.example' http://127.0.0.1/`.

> `proxy_pass` in a location sends the request on:
>
> ```
> server {
>     listen 80;
>     server_name proxy.lab.example;
>     location / {
>         proxy_pass http://app:8081;
>     }
> }
> ```
>
> The 502 comes from SELinux. The error log says "Permission denied
> while connecting to upstream": by default the web server's type
> (httpd_t) may not connect out to arbitrary ports. The boolean
> `httpd_can_network_connect` allows it: `setsebool -P
> httpd_can_network_connect on`, where `-P` makes it last.

```hint
`proxy_pass` in a location. If you get 502, read the error log: on RHEL, SELinux stops NGINX from connecting out until a boolean is on.
```

```check host=app
# why: proxy.lab.example does not get served by app1 (a 502? read the error log: SELinux, or the address)
curl -s --max-time 5 -H 'Host: proxy.lab.example' http://lb/ | grep -qx 'served by app1'
```

```solution
cat > /etc/nginx/conf.d/proxy.conf <<'X'
server {
    listen 80;
    server_name proxy.lab.example;
    location / {
        proxy_pass http://app:8081;
    }
}
X
setsebool httpd_can_network_connect on
nginx -t -q && systemctl reload nginx
```

## For good
Make sure the SELinux change lasts after a reboot: the boolean must be set persistently, with `-P`. Without it, the proxy breaks again at the next boot. Check it yourself: `semanage boolean -l | grep httpd_can_network_connect` shows on twice: the current value and the saved one.

> `getsebool` shows only the current value; `semanage boolean -l` shows
> both the current and the persistent one. If you set it without `-P`,
> run `setsebool -P httpd_can_network_connect on` now.

```hint
setsebool changes a boolean until the next boot unless given one option. `semanage boolean -l -C` lists the lasting changes.
```

```check
# why: httpd_can_network_connect is not on, or not set persistently (-P)
semanage boolean -l -C | grep -q '^httpd_can_network_connect ' &&
getsebool httpd_can_network_connect | grep -q -- '--> on$'
```

```solution
setsebool -P httpd_can_network_connect on
```

## What the backend is told
App1's `/headers` page shows what it receives. Make NGINX pass the client's own Host header (`$host`), the client's address as `X-Real-IP`, and the `X-Forwarded-For` chain. Backends need these for logs, redirects and access rules. Check it yourself: `curl -H 'Host: proxy.lab.example' http://127.0.0.1/headers` shows Host proxy.lab.example and the X-Real-IP and X-Forwarded-For headers.

> In the location, beside proxy_pass:
>
> ```
> proxy_set_header Host $host;
> proxy_set_header X-Real-IP $remote_addr;
> proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
> ```
>
> Without them, the backend sees Host `app:8081` (taken from proxy_pass)
> and lb's address as the client. `proxy_set_header` changes the request
> NGINX sends to the backend; `$proxy_add_x_forwarded_for` adds the
> client's address to whatever X-Forwarded-For it already carried, so a
> chain of proxies is kept.

```hint
`proxy_set_header NAME VALUE;` in the location. NGINX has variables for the client's Host, its address, and the forwarded-for chain with it added.
```

```check host=app
# why: app1 is not told the client's Host, X-Real-IP and X-Forwarded-For
h=$(curl -s --max-time 5 -H 'Host: proxy.lab.example' http://lb/headers)
printf '%s\n' "$h" | grep -qi '^host: proxy.lab.example$' &&
printf '%s\n' "$h" | grep -qi '^x-real-ip: [0-9]' &&
printf '%s\n' "$h" | grep -qi '^x-forwarded-for: [0-9]'
```

```solution
sed -i 's|^        proxy_pass http://app:8081;|        proxy_pass http://app:8081;\n        proxy_set_header Host $host;\n        proxy_set_header X-Real-IP $remote_addr;\n        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;|' /etc/nginx/conf.d/proxy.conf
nginx -t -q && systemctl reload nginx
```

## What the client is told
Add the response header `X-Upstream`, set to the address and port of the backend that answered (`$upstream_addr`). This is a quick way to see where a request went when debugging a pool. Check it yourself: `curl -i -H 'Host: proxy.lab.example' http://127.0.0.1/` shows X-Upstream with app's address and 8081.

> `add_header X-Upstream $upstream_addr;`. `add_header` changes the
> response to the client; `proxy_set_header` changes the request to the
> backend. Mixing them up is a classic exam question.

```hint
`add_header` sets a response header; one variable holds the address of the backend that answered.
```

```check host=app
# why: the answer has no X-Upstream header with app1's address and port
curl -s -D - -o /dev/null --max-time 5 -H 'Host: proxy.lab.example' http://lb/ | grep -qiE '^X-Upstream: [0-9.]+:8081'
```

```solution
sed -i 's|^        proxy_pass http://app:8081;|        proxy_pass http://app:8081;\n        add_header X-Upstream $upstream_addr always;|' /etc/nginx/conf.d/proxy.conf
nginx -t -q && systemctl reload nginx
```
