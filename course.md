---
course: nginx-practice
title: NGINX practice
hosts: [lb, app]
ssh_config: lab/ssh_config
check_shell: sudo -n bash -s
reset: lab/reset
---
# NGINX practice

Hands-on practice for the F5 Certified Administrator, NGINX (F5-CA,
NGINX): its four exams (Management; Configuration: Knowledge;
Configuration: Demonstrate; Troubleshooting) on NGINX Open Source, with
load balancing done in the most depth. Two virtual machines of your own:
**lb**, where NGINX runs and you work, and **app**, the backends it sends
traffic to. Every step is checked by what NGINX actually does: the checks
send requests from app, through the firewall, the way a client would.

This is not F5's course and has no exam content in it. It follows the
certification's published blueprint. The exams are 30 questions each, so
read the notes in each lesson as carefully as you do the steps: they hold
what the questions ask about (why, not only how).

## Before the first lesson

1. On this computer (Fedora or RHEL, x86_64, virtualization on, 2.5 GB of
   memory and 8 GB of disk to spare), in this course's folder: `lab/up`.
   It installs KVM and libvirt if they are missing, downloads AlmaLinux
   10, and makes both machines. The first time takes about 10 minutes.
2. `cnotes course .` (it asks once more, because `lab/up` wrote the
   ssh_config it shows you).

## How a lesson goes

- You work on lb, not on this computer. The box at the bottom says what to
  do; `$` opens a shell on lb beside the notes (its prompt says
  `student@lb`), and `sudo -i` there. From a terminal of your own:
  `lab/ssh lb` in this folder.
- The box says the task, why it matters, and a command to check your own
  work. The lesson's note, open beside it, explains the directives and the
  mistakes people make: read it when the task is new to you.
- Each step is checked every few seconds. Do it, and the box moves on.
- `h` gives a hint without the answer; `h` again shows the solution.
- Most lessons start from a clean lb, with NGINX already set up as far as
  the lesson needs (a pool of three backends, say).
- `nginx -t` before every reload. `nginx -T` prints the whole
  configuration NGINX sees.
- Stuck: the Solutions folder. `Ctrl-T` skips. What each check saw goes
  in records/.

## The backends on app

| Port | What answers |
|---|---|
| 8081, 8082, 8083 | `served by app1`, `app2`, `app3` (header `X-App`) |
| 8084 | `app4`, the spare (for a backup server) |
| 8085 | `mirror` (counts what it is sent) |
| 8443 | HTTPS, `app-tls`: a certificate from app's CA (`/_admin/ca.pem` on any HTTP port) |
| any of them | `/headers` (what it received, and from which address and port), `/cacheable` (the time, cacheable for 60 s), `/slow?s=N`, `/api/...` (JSON) |
| any of them | `/_admin/down?s=N`: stops listening for N seconds, a server that is down |
| 9001, 9002 TCP | echo: `echo1 LINE`, `echo2 LINE` |
| 5301, 5302 UDP | echo: `udp1 DATA`, `udp2 DATA` |
