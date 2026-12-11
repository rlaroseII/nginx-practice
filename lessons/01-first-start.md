---
title: NGINX's first start, and its files
section: Management
learn: systemctl, the firewall, nginx -t, nginx -T, conf.d, reload
lab: clean
---
# NGINX's first start, and its files

Everything in this course is done on lb, the lab's load balancer, not on
this computer. Press `$`: a shell on lb opens beside these notes. Its
prompt says `student@lb`; if it says your own computer's name, you are in
the wrong place. `sudo -i` there makes you root, as on the exam. (From a
terminal of your own: `lab/ssh lb` in the course's folder.)

NGINX is already installed on lb but not running. In this lesson you start
it, let clients through the firewall, learn where its configuration lives
and how it is read, and add a site of your own. Each step is checked from
app, the other machine, the way a real client would reach lb.

> NGINX is a web server, a reverse proxy, a load balancer, a content cache
> and an API gateway: one program, one configuration language. One master
> process (root) reads the configuration and opens the ports; worker
> processes (an ordinary user) handle the connections.

## Running, and at boot
Start NGINX now, and make it start at every boot. "Started" and "enabled" are separate in systemd: a service can be running now but not come back after a reboot. Check it yourself: `systemctl is-active nginx` and `systemctl is-enabled nginx` print active and enabled.

> `systemctl enable --now nginx` does both. `systemctl status nginx`
> shows the master process and its workers, and the last lines NGINX
> logged: the first place to look when it will not start.

```hint
One systemctl command starts a service and enables it at boot.
```

```check
# why: nginx is not both running and enabled at boot
systemctl is-active -q nginx && systemctl is-enabled -q nginx
```

```solution
systemctl enable --now nginx
```

## Through the firewall
Let HTTP through lb's firewall, now and permanently, so that `curl http://lb/` from app gets NGINX's welcome page. NGINX can be running perfectly and still unreachable: the firewall is a separate gate. Check it yourself: `firewall-cmd --list-services` and `firewall-cmd --permanent --list-services` both show http.

> firewalld keeps runtime rules (now) and permanent rules (at boot); add
> the service to both:
>
> ```
> firewall-cmd --add-service=http
> firewall-cmd --permanent --add-service=http
> ```
>
> `http` stands for TCP port 80; `https` for 443. Any other port is
> added as `--add-port=8090/tcp`.

```hint
firewalld knows http as a service; change the permanent rules and the ones in force (or reload after).
```

```check host=app
# why: app cannot get the page from lb on port 80: is http allowed in lb's firewall, and nginx running?
[ "$(curl -s -o /dev/null -w '%{http_code}' --max-time 5 http://lb/)" = 200 ]
```

```solution
firewall-cmd -q --permanent --add-service=http
firewall-cmd -q --reload
```

## Where things are
Look around before changing anything: `nginx -V` (version, build options, file paths), `/etc/nginx/nginx.conf`, `ls /etc/nginx/conf.d /etc/nginx/default.d`, and `nginx -T | less`. Knowing how the files fit together is half of every NGINX question. Then press `Enter`.

> `nginx.conf` is the main file. Its contexts nest: main (the top) holds
> `events {}` and `http {}`; `http` holds `server {}` blocks; a server holds
> `location {}` blocks. `include` pulls files in where it stands, in name
> order: `include /etc/nginx/conf.d/*.conf;` sits inside `http {}`, so
> files there hold server blocks, not stream or events settings.
>
> A directive set in an outer context is inherited by the inner ones
> unless they set it themselves. Directives that can repeat (add_header,
> proxy_set_header) are replaced as a whole, not added to: one add_header
> in a location and the server's add_headers are gone there.
>
> `nginx -t` checks the configuration; `nginx -T` checks it and prints
> all of it, includes resolved: what NGINX will really run.

## A server of your own
Make `/etc/nginx/conf.d/hello.conf`: a server for the name `hello.lab.example` on port 80 that answers every request with `return 200 "hello from nginx\n";`. Then check it with `nginx -t` and reload. A file per site in conf.d is the usual layout. Check it yourself: `curl -H 'Host: hello.lab.example' http://127.0.0.1/` prints hello from nginx.

> A minimal server block:
>
> ```
> server {
>     listen 80;
>     server_name hello.lab.example;
>     return 200 "hello from nginx\n";
> }
> ```
>
> The `-H 'Host: ...'` in curl sends that name, as a browser would after
> looking it up, so you can test a site before DNS knows it.
>
> `systemctl reload nginx` (or `nginx -s reload`) makes the master read
> the configuration again and start new workers; the old workers finish
> what they are doing first, so nobody is cut off. A configuration that
> fails `nginx -t` is not loaded at all: the old one keeps running,
> which is why you test first.

```hint
A `server {}` block needs `listen` and `server_name`; `return` answers with a code and a text. `nginx -t` names the file and line of a mistake.
```

```check host=app
# why: a request for hello.lab.example does not get exactly: hello from nginx
curl -s --max-time 5 -H 'Host: hello.lab.example' http://lb/ | grep -qx 'hello from nginx'
```

```solution
cat > /etc/nginx/conf.d/hello.conf <<'X'
server {
    listen 80;
    server_name hello.lab.example;
    return 200 "hello from nginx\n";
}
X
nginx -t -q && systemctl reload nginx
```
