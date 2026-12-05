# NGINX practice

Hands-on lessons for the F5 Certified Administrator, NGINX (F5-CA, NGINX),
run by [cnotes](https://github.com/rlaroseII/cnotes) on two virtual
machines of your own, with load balancing in the most depth. Each step is
checked by what NGINX actually does: the checks send requests from the
backend machine, through lb's firewall, the way a client would.

This is an independent practice course. It is not affiliated with or
endorsed by F5, and it contains no exam content: it follows the
certification's published blueprint (NGINX Open Source). The four exams
are 30 questions in 30 minutes each, so the lessons' notes (the quoted
paragraphs) matter as much as the steps: they carry the why.

## Start

Everything runs on one computer. You need Fedora or RHEL (x86_64) with
virtualization turned on in the firmware, about 2.5 GB of memory and 8 GB
of disk to spare, and sudo.

```sh
git clone https://github.com/rlaroseII/nginx-practice
cd nginx-practice
lab/up                  # about 10 minutes the first time
cnotes course .
```

`lab/up` checks the computer, installs KVM, libvirt and virt-install if
they are missing, makes the libvirt network `nginx-lab`
(192.168.160.0/24) and a storage pool, downloads AlmaLinux 10's cloud
image (once; its sha256 checked against AlmaLinux's), makes both machines
with cloud-init, sets them up (`lab/provision-*.sh`), and keeps a clean
copy of each. Run it again to start the machines; `--rebuild` to make them
anew. It can run beside the EX200 lab (another network, other names).

| Script | What it does |
|---|---|
| `lab/up` | build, or start what is built |
| `lab/reset clean [lb app]` | a machine back to clean, in about a minute (cnotes runs it before each lesson) |
| `lab/ssh lb` | a shell on a machine (`lab/ssh app` for the other), as student; `sudo -i` for root |
| `lab/console lb` | the machine's console (Ctrl-] leaves) |
| `lab/down` | remove the machines (`--all`: the network, pool and image too) |

## The lab

| Machine | Address | What it is |
|---|---|---|
| lb | 192.168.160.10 | NGINX (installed, not started), 1 GiB; SELinux enforcing, firewalld running |
| app | 192.168.160.20 | the backends (`lab-app.py`), 768 MiB |

app's backends: HTTP on 8081-8083 (`served by app1`..`app3`), 8084 (a
spare, for a backup server) and 8085 (a mirror that counts); on each,
`/headers`, `/cacheable`, `/slow?s=N`, `/api/...`, and
`/_admin/down?s=N` to make that server stop listening for a while. HTTPS
on 8443 (`app-tls`, a certificate from app's own CA, served at
`/_admin/ca.pem`). TCP echo on 9001-9002, UDP echo on 5301-5302.

Logins: `student` / `student` (sudo without a password), `root` /
`redhat`. Reachable only from this computer.

## Lessons, and the blueprint

| Exam | Lessons |
|---|---|
| Management | 01 First start and the files (roles, layout, includes, inheritance), 02 Processes, users and permissions; shared memory zones in 11, 13, 14 |
| Configuration: Knowledge | 03 Server blocks and the default server, 04 Locations, 05 A reverse proxy, 06 An API gateway, 07 A backend on a Unix socket; **load balancing:** 08 A pool, 09 Weights and algorithms, 10 When a server fails, 11 Shared memory, keepalives and mirroring, 12 TCP and UDP; 13 A content cache |
| Configuration: Demonstrate | 14 Rate, connection and bandwidth limits, 15 Restricting access, 16 Logging, 17 HTTPS, 18 TLS to the backend, passthrough, client certificates |
| Troubleshooting | 19 TLS that does not work (a key that does not match, an expired certificate, a wrong name), 20 Broken on purpose (start failures, SELinux ports, reload versus restart); 04 (location precedence, add_header inheritance), 03 (default servers), 05 (a 502 from SELinux), 02 (a 403 from permissions) |

## Practice exams

`questions/` holds one practice exam per certification exam: 122 items,
each with an explanation. Management is questions only, like the real
one; the other three mix questions with hands-on tasks on lb, graded at
the end by what NGINX does (the Troubleshooting exam starts with seven
sites broken in different ways).

```sh
cnotes course . --quiz                      # pick an exam; timed
cnotes course . --quiz --exam Troubleshooting
cnotes course . --practice --exam Management   # answers as you go, no clock
```

In a task, `s` opens a shell on lb. Each exam with tasks resets lb first.
The 70% pass mark is this course's; F5 sets the real one.

## Is every lesson right?

`cnotes course . --verify` resets lb before each lesson and exam, runs its
setup, and for each step and task runs the check (which should fail), the
solution, then the check again (which must pass).

All 20 lessons and the exams' 18 tasks (82 checks) pass `--verify`
against real NGINX (1.24) with the same layout as lb's, the real
backends, and stand-ins for systemctl, firewalld and SELinux. Two lesson
checks (01's firewall step, 05's SELinux boolean) passed before their
solution there only because the stand-ins allow everything. Run it on the
real lab once: the SELinux and firewall parts were not exercised by that
test.

## License

MIT. Written by Rick Larose.
