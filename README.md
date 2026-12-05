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
`/_admin/down?s=N` to make that server stop listening for a while. TCP
echo on 9001-9002, UDP echo on 5301-5302.

Logins: `student` / `student` (sudo without a password), `root` /
`redhat`. Reachable only from this computer.

## Lessons, and the blueprint

| Exam | Lessons |
|---|---|
| Management | 01 First start and the files (roles, layout, includes, inheritance), 02 Processes, users and permissions; shared memory zones in 09, 11, 12 |
| Configuration: Knowledge | 03 Server blocks and the default server, 04 Locations, 05 A reverse proxy; **load balancing:** 06 A pool, 07 Weights and algorithms, 08 When a server fails, 09 Shared memory, keepalives and mirroring, 10 TCP and UDP; 11 A content cache |
| Configuration: Demonstrate | 12 Rate, connection and bandwidth limits, 13 Restricting access, 14 Logging, 15 HTTPS |
| Troubleshooting | 16 Broken on purpose (start failures, SELinux ports, reload versus restart); 04 (location precedence, add_header inheritance), 03 (default servers), 05 (a 502 from SELinux), 02 (a 403 from permissions) |

Not yet covered: an API gateway lesson, proxying to a Unix socket,
end-to-end TLS and passthrough done by hand (both are in 15's notes),
client certificates, invalid-certificate troubleshooting, and a bank of
practice questions in the exams' format.

## Is every lesson right?

`cnotes course . --verify` resets lb before each lesson, runs its setup,
and for each step runs the check (which should fail), the step's
solution, then the check again (which must pass).

All 16 lessons (51 checks) pass `--verify` against real NGINX (1.24) with
the same layout as lb's, the real backends, and stand-ins for systemctl,
firewalld and SELinux. Run it on the real lab once: the SELinux and
firewall parts were not exercised by that test.

## License

MIT. Written by Rick Larose.
