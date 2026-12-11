---
title: Processes, users and permissions
section: Management
learn: master and workers, the user directive, worker_processes, file permissions, SELinux types
lab: clean
---
# Processes, users and permissions

NGINX is running on lb. In this lesson: see which processes it runs and as
which user, change how many workers it has, and serve files from a folder
of your own, which brings in the two things that decide whether a worker
may read a file: ordinary permissions and SELinux. Most 403s on a real
server come from one or the other.

```setup
set -e
firewall-cmd -q --permanent --add-service=http
firewall-cmd -q --reload
systemctl enable -q --now nginx
```

## Who runs what
See NGINX's processes and their users: `ps -o user,pid,ppid,cmd -C nginx`. The master runs as root, and the workers, whose parent (PPID) is the master, as `nginx`, the user named by the `user` directive at the top of nginx.conf. Then press `Enter`.

> The master needs root to open ports below 1024 and read the private
> keys; it does no request work. Workers run as the `user` directive's
> user: every file NGINX serves must be readable by that user, and every
> folder on the way to it must let them through (x).

## Two workers
Set `worker_processes` to 2 in nginx.conf, and reload. Workers do the actual request handling; their number is a tuning choice. Check it yourself: `ps -o pid,ppid,cmd -C nginx` shows the master and exactly two worker processes.

> `worker_processes auto;` (the default here) means one per CPU. Each
> worker handles many connections at once (`worker_connections` in
> `events {}`): NGINX does not need a process per connection.

```hint
`worker_processes` is in nginx.conf's main context. `ps -C nginx -o user,pid,cmd` shows the master and its workers.
```

```check
# why: the running master does not have exactly two worker processes (reloaded?)
[ "$(ps --ppid "$(cat /run/nginx.pid)" -o cmd= | grep -c 'worker process')" = 2 ]
```

```solution
sed -i 's/^worker_processes.*/worker_processes 2;/' /etc/nginx/nginx.conf
nginx -t -q && systemctl reload nginx
```

## Files it may read
Serve the folder `/srv/site` for the name `site.lab.example`, with an `index.html` that says `site works`. Make files 644 and folders 755, owned by root, and label `/srv/site` for SELinux with a rule (`semanage fcontext`) so that a relabel keeps it. Check it yourself: `curl -H 'Host: site.lab.example' http://127.0.0.1/` prints site works, and `ls -Zd /srv/site` shows httpd_sys_content_t.

> The server block uses `root`, the folder that request paths are looked
> up under, and `index`, the file served for a folder:
>
> ```
> server {
>     listen 80;
>     server_name site.lab.example;
>     root /srv/site;
>     index index.html;
> }
> ```
>
> On RHEL, nginx runs as the SELinux type httpd_t and may read files of
> type httpd_sys_content_t (as in /usr/share/nginx/html and /var/www). A
> folder made in /srv gets var_t: the permissions say yes, SELinux says
> no, and the client gets 403. Add a rule and apply it:
>
> ```
> semanage fcontext -a -t httpd_sys_content_t '/srv/site(/.*)?'
> restorecon -Rv /srv/site
> ```
>
> `ls -Z` shows labels; `ausearch -m AVC -ts recent` shows denials.

```hint
Three things must allow it: a `root` for the server, the worker's user reaching the files (modes), and the SELinux type for web content (`ls -Z`; a rule, then restorecon).
```

```check host=app
# why: site.lab.example does not serve site works (the error log says whether it is the root, the modes or SELinux)
curl -s --max-time 5 -H 'Host: site.lab.example' http://lb/ | grep -qx 'site works'
```

```solution
mkdir -p /srv/site
echo 'site works' > /srv/site/index.html
chmod 755 /srv/site
chmod 644 /srv/site/index.html
semanage fcontext -a -t httpd_sys_content_t '/srv/site(/.*)?'
restorecon -R /srv/site
cat > /etc/nginx/conf.d/site.conf <<'X'
server {
    listen 80;
    server_name site.lab.example;
    root /srv/site;
    index index.html;
}
X
nginx -t -q && systemctl reload nginx
```

## Not readable, on purpose
Make `/srv/site/secret.html` (any text) readable by root only (mode 600). From app it should now get 403 Forbidden, and the error log should say why. This shows the worker, not root, opening files. Check it yourself: `curl -H 'Host: site.lab.example' http://127.0.0.1/secret.html` gets 403, and `tail -2 /var/log/nginx/error.log` says "Permission denied".

> `tail /var/log/nginx/error.log`: "Permission denied" with the path. The
> worker, not root, opens the file.

```hint
chmod takes the mode in octal; the worker runs as nginx, not root. The error log says permission denied.
```

```check host=app
# why: secret.html does not get 403 from app
[ "$(curl -s -o /dev/null -w '%{http_code}' --max-time 5 -H 'Host: site.lab.example' http://lb/secret.html)" = 403 ]
```

```solution
echo secret > /srv/site/secret.html
chmod 600 /srv/site/secret.html
restorecon /srv/site/secret.html
```
