---
exam: Management
count: 30
minutes: 30
pass: 70
---
Practice for the Management exam: when to use NGINX, its files and
contexts, users and processes, shared memory zones. Questions only, like
the exam. (The exam's pass mark is F5's; 70% here is this course's.)

## Which roles can a single NGINX Open Source instance play? (Choose three.)
- [x] Reverse proxy
- [x] Load balancer
- [x] Content cache
- [ ] Active health checker of upstream servers

> NGINX Open Source is a web server, reverse proxy, load balancer, cache
> and API gateway. Active health checks (probing backends on their own)
> are NGINX Plus; Open Source checks passively, from real traffic.

## A company serves static files and wants to add caching and TLS in front of three application servers without new hardware. What fits best?
- [ ] A separate web server on each application server
- [x] NGINX as a reverse proxy that terminates TLS, caches, and load balances to the three
- [ ] DNS round robin across the three application servers
- [ ] An NGINX stream block for each application server

> One reverse proxy can terminate TLS, cache and balance. DNS round
> robin cannot cache, terminate TLS or notice a failed server.

## Where is NGINX's main configuration file on RHEL and most Linux packages?
- [ ] /usr/local/nginx/nginx.conf
- [x] /etc/nginx/nginx.conf
- [ ] /etc/nginx/sites-available/default
- [ ] /var/lib/nginx/nginx.conf

> /etc/nginx/nginx.conf; `nginx -V` shows the compiled-in path
> (--conf-path). sites-available is a Debian convention, included from it.

## Which command shows the whole configuration NGINX will use, with every include resolved?
- [ ] nginx -t
- [x] nginx -T
- [ ] nginx -V
- [ ] nginx -s reload

> -T tests the configuration and prints it all; -t only tests; -V
> prints the version and build options.

## Where does `include /etc/nginx/conf.d/*.conf;` place the files it includes?
- [ ] At the end of nginx.conf
- [ ] At the top of nginx.conf, before events
- [x] Exactly where the include directive stands
- [ ] In a new http context of its own

> An include is replaced by the files' contents where it stands. On RHEL
> it is inside `http {}`, so those files hold server blocks.

## In what order are the files matched by an include with a wildcard read?
- [ ] Newest first
- [ ] In the order they were created
- [x] In alphabetical order of their names
- [ ] In random order

> Matches are included in name order, so `00-default.conf` comes before
> `site.conf`. That matters for the first server on a port, which is the
> default unless one says default_server.

## Which context holds `worker_connections`?
- [ ] http
- [ ] main
- [x] events
- [ ] server

> `events { worker_connections 1024; }`.

## A directive is set in `http {}` and again in one `server {}`. What does that server use?
- [x] Its own value; the others inherit the http value
- [ ] The http value, always
- [ ] Both values, merged
- [ ] Neither: NGINX refuses to start

> Inner contexts inherit from outer ones unless they set the directive
> themselves.

## `add_header X-A 1;` is in a server, and a location in it has `add_header X-B 2;`. What does a response from that location carry?
- [ ] X-A and X-B
- [x] X-B only
- [ ] X-A only
- [ ] Neither

> Array-like directives (add_header, proxy_set_header) are inherited only
> when the inner context has none of its own: one add_header in the
> location replaces the whole inherited set.

## Which process runs as root in a standard NGINX setup?
- [x] The master process
- [ ] Every worker process
- [ ] The cache manager
- [ ] None of them

> The master reads the configuration, opens ports (below 1024 too) and
> reads keys, then starts workers as the `user` directive's user.

## Which directive sets the user the worker processes run as?
- [ ] worker_user
- [x] user
- [ ] run_as
- [ ] group

> `user nginx;` (optionally `user nginx nginx;` for the group) in the
> main context.

## NGINX returns 403 for /srv/site/index.html. The file is 644 root:root and /srv/site is 700 root:root. Why?
- [ ] The file must be owned by nginx
- [x] The worker (user nginx) cannot enter /srv/site: folders need x for it
- [ ] 644 is too open for NGINX
- [ ] NGINX cannot serve files outside /usr/share/nginx/html

> Every folder on the path must let the worker's user through (x), and
> the file must be readable by it. Ownership by root is fine.

## Permissions are right, yet NGINX on RHEL returns 403 for files in a new folder /srv/site. What is the likely cause?
- [ ] The firewall
- [x] SELinux: the folder has type var_t, not httpd_sys_content_t
- [ ] worker_processes is too low
- [ ] The index directive is missing a file name

> `ls -Z`, then `semanage fcontext -a -t httpd_sys_content_t
> '/srv/site(/.*)?'` and `restorecon -R /srv/site`.

## What does `worker_processes auto;` do?
- [ ] Starts one worker per connection
- [x] Starts one worker per CPU core
- [ ] Starts workers only when traffic arrives
- [ ] Lets the kernel pick the number each minute

> One worker per core; each handles many connections at once.

## Why does NGINX need far fewer processes than connections?
- [ ] It queues connections and handles one at a time
- [x] Each worker handles many connections at once with an event loop
- [ ] It hands connections to the kernel to answer
- [ ] It starts threads per connection

> NGINX is event-driven and non-blocking: a worker multiplexes thousands
> of connections (epoll on Linux).

## Why do some directives need a shared memory zone?
- [ ] To store the configuration file
- [x] So every worker process sees the same state (counters, cache keys, upstream status)
- [ ] To keep logs in memory
- [ ] To share TLS private keys between servers

> Workers are separate processes. State that must be common, such as
> rate-limit counters, cache keys or an upstream's state, lives in a zone.

## Which directives define a shared memory zone? (Choose three.)
- [x] limit_req_zone
- [x] proxy_cache_path ... keys_zone=
- [x] zone (in an upstream)
- [ ] proxy_buffers

> Also limit_conn_zone and ssl_session_cache shared:. proxy_buffers is
> per-connection memory, not shared.

## An upstream without a `zone`, and four workers. What is true?
- [ ] NGINX refuses to start
- [x] Each worker keeps its own round-robin position and failure counts
- [ ] Only one worker may use the upstream
- [ ] Requests are sent to every server at once

> Without a zone each worker balances and counts failures on its own.

## About how many keys does 1 MB of a cache's keys_zone hold?
- [ ] About 1,000
- [x] About 8,000
- [ ] About 80,000
- [ ] About 1,000,000

> NGINX's documentation: one megabyte stores about 8 thousand keys.

## Which signal does `nginx -s reload` send to the master?
- [x] HUP
- [ ] TERM
- [ ] USR1
- [ ] KILL

> HUP: re-read the configuration, start new workers, let the old ones
> finish. -s quit is QUIT, -s stop is TERM, -s reopen is USR1.

## What happens on a reload when the new configuration has a syntax error?
- [ ] NGINX stops
- [x] The master keeps running the old configuration and logs the error
- [ ] The workers restart with no configuration
- [ ] NGINX loads the parts that are valid

> A reload never takes down a running NGINX for a bad file: test with
> `nginx -t` first anyway.

## Which command stops NGINX gracefully, letting workers finish their requests?
- [ ] nginx -s stop
- [x] nginx -s quit
- [ ] kill -9 on the master
- [ ] nginx -s reopen

> quit is graceful (QUIT); stop is fast (TERM).

## After log files are rotated, which tells NGINX to open new ones?
- [ ] nginx -s reload only
- [x] nginx -s reopen (USR1 to the master)
- [ ] Nothing: it writes to the new names on its own
- [ ] A restart is required

> USR1 makes NGINX reopen its log files; logrotate's postrotate does this.

## Where does NGINX write its master's process id on RHEL?
- [ ] /var/log/nginx/nginx.pid
- [x] /run/nginx.pid (the pid directive)
- [ ] /etc/nginx/nginx.pid
- [ ] It does not write one

> `pid /run/nginx.pid;` in nginx.conf; signals go to that process.

## What does `nginx -V` (capital V) print?
- [ ] The configuration
- [x] The version, compiler and configure arguments (modules, paths)
- [ ] Only the version number
- [ ] The workers' status

> -v is the version alone; -V adds how it was built, which tells which
> modules are in.

## Which module, in NGINX Open Source, reports active connections and requests handled?
- [x] stub_status
- [ ] api
- [ ] status_zone
- [ ] health_check

> `location = /status { stub_status; }`. The api module and its live
> dashboard are NGINX Plus.

## Which are NGINX Plus features, not Open Source? (Choose two.)
- [x] Active health checks (health_check)
- [x] Cookie-based session persistence (sticky cookie)
- [ ] ip_hash
- [ ] Weighted round robin

> ip_hash and weights are in Open Source; health_check and sticky are
> NGINX Plus.

## Which directive in the main context loads a dynamic module?
- [ ] include_module
- [x] load_module
- [ ] module
- [ ] use

> `load_module modules/ngx_stream_module.so;`. On RHEL, packages drop
> such lines in /usr/share/nginx/modules/*.conf, included from nginx.conf.

## Where must a `stream {}` block go?
- [ ] Inside http {}
- [ ] Inside a server {}
- [x] At the top level of the configuration, beside http {}
- [ ] Inside events {}

> stream (TCP/UDP) is a sibling of http. Files in conf.d (included inside
> http) cannot hold it.

## Which command checks the configuration without starting NGINX?
- [x] nginx -t
- [ ] systemctl status nginx
- [ ] nginx -s check
- [ ] nginx -q

> nginx -t parses and checks every file, loads certificates and keys,
> and reports the first error with its file and line.
