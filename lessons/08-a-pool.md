---
title: A pool of servers
section: Load balancing
learn: upstream, round robin, down, what NGINX does that others do not
lab: clean
---
# A pool of servers

Load balancing is NGINX's headline job and the certification tests it in
the most depth. Three copies of the app run on app's ports 8081, 8082 and
8083; lb puts them behind one name and spreads requests across them, so
that one copy can fail or be taken out for maintenance without clients
noticing. In this lesson: the pool, taking a server out, and putting it
back.

```setup
set -e
firewall-cmd -q --permanent --add-service=http
firewall-cmd -q --reload
setsebool -P httpd_can_network_connect on
systemctl enable -q --now nginx
```

> An `upstream NAME { server ...; }` block (in http, or in stream for TCP
> and UDP) is the pool; `proxy_pass http://NAME;` sends to it. Round robin
> is the default. NGINX Open Source checks backends passively: a server
> that fails real requests is marked unavailable for a while. Active
> health checks (probing on their own), sticky cookies and changing the
> pool through an API are NGINX Plus.

## The pool
Make the upstream `backend` with `app:8081`, `app:8082` and `app:8083`, and a server for the names `lb` and `lb.lab.example` that proxies to it. Nine requests from app should reach all three. Check it yourself: `for i in $(seq 9); do curl -s -H 'Host: lb' http://127.0.0.1/; done` names app1, app2 and app3 in turn.

> ```
> upstream backend {
>     server app:8081;
>     server app:8082;
>     server app:8083;
> }
>
> server {
>     listen 80;
>     server_name lb lb.lab.example;
>     location / {
>         proxy_pass http://backend;
>     }
> }
> ```
>
> With no method named, NGINX uses round robin: each new request goes to
> the next server in the list.

```hint
An `upstream NAME {}` block (in http) lists servers; `proxy_pass http://NAME;` uses it. Round robin is the default.
```

```check host=app
# why: nine requests to lb did not reach app1, app2 and app3 three times each
r=$(for i in $(seq 9); do curl -s --max-time 5 http://lb/; done | sort | uniq -c | awk '{ print $1 }' | tr '\n' ' ')
[ "$r" = '3 3 3 ' ]
```

```solution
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
nginx -t -q && systemctl reload nginx
```

## One out for maintenance
Take app3 out of the pool without deleting its line, by marking it `down`, and reload. Requests then go to app1 and app2 only. This is how you take a server out to patch it. Check it yourself: nine requests name only app1 and app2.

> `down` keeps the server in the configuration (and keeps ip_hash's and
> hash's mapping for the others stable) while sending it nothing. Remove
> the line and the mapping changes.

```hint
A server line takes parameters after the address; one marks it unavailable without removing it.
```

```check host=app
# why: requests still reach app3, or do not share app1 and app2 evenly
r=$(for i in $(seq 8); do curl -s --max-time 5 http://lb/; done | sort | uniq -c | awk '{ print $1 " " $NF }' | tr '\n' ' ')
[ "$r" = '4 app1 4 app2 ' ]
```

```solution
sed -i 's|server app:8083;|server app:8083 down;|' /etc/nginx/conf.d/lb.conf
nginx -t -q && systemctl reload nginx
```

## Back in
Put app3 back in the pool (remove `down`) and reload. Check it yourself: nine requests reach all three again.

> After every change to a pool: `nginx -t`, reload, and send a few
> requests to see the spread. A reload is safe under load: requests in
> flight finish on the old workers.

```hint
Take the parameter off again, `nginx -t`, reload.
```

```check host=app
# why: requests do not reach all three apps again
r=$(for i in $(seq 6); do curl -s --max-time 5 http://lb/; done | sort -u | wc -l)
[ "$r" = 3 ]
```

```solution
sed -i 's|server app:8083 down;|server app:8083;|' /etc/nginx/conf.d/lb.conf
nginx -t -q && systemctl reload nginx
```
