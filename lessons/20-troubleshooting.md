---
title: Broken on purpose
section: Troubleshooting
learn: nginx -t, systemctl status, journalctl, the error log, SELinux ports, reload versus restart
lab: clean
---
# Broken on purpose

lb starts this lesson broken: NGINX does not start. A methodical order of
looking beats guessing: what systemd says, what `nginx -t` says, what the
logs say, and whether SELinux or the firewall is involved. In this lesson
you find why, fix it, get the site served, then change it without dropping
anyone.

```setup
set -e
firewall-cmd -q --permanent --add-service=http
firewall-cmd -q --reload
mkdir -p /srv/maint
echo 'down for maintenance' > /srv/maint/index.html
semanage fcontext -a -t httpd_sys_content_t '/srv/maint(/.*)?'
restorecon -R /srv/maint
cat > /etc/nginx/conf.d/maint.conf <<'X'
server {
    listen 8090;
    server_name _;
    root /srv/maint
}
X
systemctl enable -q nginx
systemctl restart nginx 2>/dev/null || true
```

> The order to look: `systemctl status nginx` (did it start, and the last
> lines it logged), `nginx -t` (is the configuration valid; it names the
> file and line), `journalctl -u nginx`, `/var/log/nginx/error.log`, and
> for "Permission denied" `ausearch -m AVC -ts recent`.
>
> Error codes: 404 no such file; 403 not allowed (permissions, SELinux,
> deny, an index missing in a folder); 502 the backend refused or broke
> the connection; 504 the backend took too long; 413 the request body was
> larger than `client_max_body_size`.

## It does not start
Make the configuration valid, so that `nginx -t` passes. Read its message carefully: it names the file, the line and what it did not understand. Check it yourself: `nginx -t` ends with "test is successful".

> `nginx -t` stops at the first error, so there may be more than one:
> run it again after each fix. Typical errors are a missing `;`, a `}`
> missing or extra, a directive in the wrong context ("is not allowed
> here"), and a file that does not exist. `nginx -T` prints the whole
> configuration with includes, which helps when the error is in a file
> you did not expect.

```hint
`nginx -t` names the file and the line; the mistake may be on the line before.
```

```check
# why: nginx -t still fails
nginx -t -q 2>/dev/null
```

```solution
sed -i 's|^    root /srv/maint$|    root /srv/maint;|' /etc/nginx/conf.d/maint.conf
```

## Running, and serving 8090
Get NGINX running, serving the maintenance page on port 8090 to app. A valid configuration is not the same as a working service. Check it yourself: `systemctl is-active nginx` prints active, and `curl http://127.0.0.1:8090/` shows the page.

> nginx -t passing does not mean it can start: binding port 8090 is
> refused by SELinux (only ports labelled http_port_t), and the firewall
> must let 8090 in. `semanage port -l | grep http_port_t`.

```hint
Three things can stop it: SELinux's port labels (`semanage port -l`), the firewall, and the service itself (`systemctl status`, the error log).
```

```check host=app
# why: app does not get the maintenance page on lb:8090 (SELinux port, firewall, the service)
curl -s --max-time 5 http://lb:8090/ | grep -qx 'down for maintenance'
```

```solution
semanage port -a -t http_port_t -p tcp 8090
firewall-cmd -q --permanent --add-port=8090/tcp
firewall-cmd -q --reload
systemctl restart nginx
```

## A change without a restart
Change the page to say `back soon`, and apply it with a reload, not a restart: the master process should stay the same one that has been running, with new workers under it. A reload drops nobody; a restart drops every connection. Check it yourself: note the master's PID with `systemctl show -p MainPID nginx` before and after: it is unchanged.

> A reload (`systemctl reload nginx`, `nginx -s reload`, or `kill -HUP`
> the master) keeps the master and its open ports; new workers start with
> the new configuration and old ones finish their requests. A restart
> drops every connection. `nginx -s quit` stops gracefully, `nginx -s
> stop` at once (TERM). `kill -USR1` reopens the log files (after
> rotating them).

```hint
A reload keeps the master and starts new workers; a restart starts a new master. Note the master's pid first (`/run/nginx.pid`).
```

```check
# why: the page does not say back soon, or the master was restarted instead of reloaded
pid=$(cat /run/nginx.pid) &&
m=$(ps -o etimes= -p "$pid" | tr -d ' ') &&
w=$(ps --ppid "$pid" -o etimes=,cmd= | awk '/worker process/ { print $1 }' | sort -n | head -1) &&
[ -n "$w" ] && [ $((m - w)) -ge 2 ] &&
curl -s --max-time 5 http://127.0.0.1:8090/ | grep -qx 'back soon'
```

```solution
sleep 3
echo 'back soon' > /srv/maint/index.html
systemctl reload nginx
sleep 1
```
