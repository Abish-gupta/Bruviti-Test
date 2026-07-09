# Welcome, Abhishek Gupta

Hi Abhishek — you have a private cloud Linux sandbox prepared
just for you for this exercise. It runs in your browser, no install
needed. Everything is set up; just log in and go.

## How to log in

1. Open this URL in any modern browser (Chrome, Safari, Firefox, Edge):

       https://ta-01kx2tp6famgtj79nms9c6858s-7681-26wkzi576aha2rh3bhb920bmu.w.modal.host

2. When prompted for credentials, enter:

       Username: abhishek
       Password: o2KGhxH10ijMCJ3c

3. You'll land in a terminal at `/workspace`. Your working directory is
   `/workspace/work/` — that's where you do your work.

You can open the URL in **multiple browser tabs or windows** to get
multiple independent terminals — see "Multiple terminals" below.

## Your workspace

This sandbox is **the** place where your work lives. There's no remote
GitHub repository to push to and nothing to log into — just code in
`/workspace/work/`.

A local git repo is already initialised there for you, so commit as
you go:

```bash
cd /workspace/work
# edit files…
git add -A
git commit -m "describe what you did"
git log --oneline           # local history, no remote
```

When the interview ends, the interviewer pulls a `workspace.tar.gz`
of your whole `/workspace/` — including the `.git/` history — for
review. You don't have to do anything special to save your work; it's
captured automatically when the sandbox is torn down.

If you want to also push to your own GitHub account during the
session, you can — just add a remote and push as you normally would.
It's not required.

## What is available

The sandbox is a fresh Debian Linux container with:

- **Claude Code** (`claude`) — Anthropic's coding agent. Pre-authenticated.
- **Codex** (`codex`) — OpenAI's coding agent. Pre-authenticated.
- Node.js 20, Python 3.12, `uv`, `git`, `ripgrep`, `jq`, `tmux`, `vim`, `less`
- Standard build tools (`build-essential`)

You don't need to log in to either Claude or Codex. They're ready.
You don't need any API keys. Don't try to add your own — they aren't needed.

## How to use the agents

**Claude (interactive):** just type
```
claude
```
This drops you into the Claude Code TUI. Tell it what you want to build.

**Claude (one-shot):**
```
echo "explain this codebase" | claude --print
```

**Codex (interactive):** just type
```
codex
```
This opens the Codex TUI in `/workspace`.

**Codex (one-shot):**
```
codex exec "write a python script that prints prime numbers up to 100"
```

Both agents can read and write files in `/workspace`. They can run
shell commands, install packages, clone repos, run tests — treat them
like a junior engineer pair-programming with you.

## Multiple terminals

Open the same login URL in as many browser tabs (or windows) as you
want. Each tab is an **independent shell** — its own bash process,
its own command history, its own scrollback. They all share the same
container, the same `/workspace` filesystem, the same installed
packages, and the same Claude/Codex authentication.

Useful patterns:

- **One tab for Claude, another for Codex.** Keep both agents going
  in parallel.
- **Editor tab + runner tab.** `vim main.py` in one; `python3 main.py`
  in another so you don't have to keep dropping in and out of the editor.
- **Long-running server + dev terminal.** Start a dev server
  (`python3 -m http.server 8000`, `npm run dev`, etc.) in one tab and
  leave it running while you work in another.
- **Claude/Codex while watching logs.** `tail -f` a logfile in one
  tab while the agent edits code in another.

Closing a tab just ends that one shell — the others (and any
background processes you launched) keep running. If you accidentally
close everything, just open the URL again; your files in `/workspace`
are safe.

For a single-tab multi-pane setup, `tmux` is also pre-installed
(`tmux new -s work`).

## Common workflows

```bash
# Clone something to start from
git clone https://github.com/<user>/<repo>.git
cd <repo>

# Install Python deps
uv pip install -r requirements.txt
# or
pip install -r requirements.txt

# Install Node deps
npm install

# Run your code
python3 main.py
node index.js
```

## Running web servers / APIs and viewing them in your browser

A few common dev-server ports are auto-forwarded from inside your
sandbox to public HTTPS URLs. Bind your server to **0.0.0.0** (not
`127.0.0.1`) on one of these ports and the corresponding URL becomes
reachable from your laptop browser:

- **Port 3000** → https://ta-01kx2tp6famgtj79nms9c6858s-3000-26wkzi576aha2rh3bhb920bmu.w.modal.host
- **Port 5173** → https://ta-01kx2tp6famgtj79nms9c6858s-5173-26wkzi576aha2rh3bhb920bmu.w.modal.host
- **Port 8000** → https://ta-01kx2tp6famgtj79nms9c6858s-8000-26wkzi576aha2rh3bhb920bmu.w.modal.host
- **Port 8080** → https://ta-01kx2tp6famgtj79nms9c6858s-8080-26wkzi576aha2rh3bhb920bmu.w.modal.host

Examples:

```bash
# Static file server (port 8000)
python3 -m http.server 8000 --bind 0.0.0.0

# Vite dev server (port 5173)
npm run dev -- --host 0.0.0.0

# Express / node app on port 3000
node server.js              # most node apps already bind 0.0.0.0
```

If you need a port that isn't on the list above, ask your interviewer
to provision a sandbox with that port added.

The dev-server URLs are HTTPS, no authentication required (so don't
serve secrets through them). They go down when your sandbox does.

## Time and resources

- **8 vCPU, 16 GiB RAM** — plenty for compiling, running tests, dev servers.
- **24 hour budget** — your sandbox runs continuously for up to 24 hours
  from when it was created. After that it's automatically retired.
- **No idle timeout** — the sandbox stays alive even if you step away
  for hours. You can close your browser tab, come back later, log in
  again with the same URL/creds, and pick up exactly where you left
  off (anything in `/workspace/` is right where you left it).

If your sandbox does die (e.g. someone hit the 24h cap or the
interviewer manually tore it down), ask for a fresh URL.

## Saving your work

`/workspace` is the only directory you should put work in. Anything else
is wiped when the container restarts.

When you're done, leave it as-is. The interviewer will retrieve a copy
of your work after the session.

## Troubleshooting

- **Browser shows "401 Unauthorized"** — re-enter the username and password
  exactly. No spaces, password is case-sensitive.
- **Terminal seems frozen** — press `Enter`, or refresh the page and reconnect.
  Your shell history and files are preserved.
- **`claude` or `codex` says "not logged in"** — should not happen. Tell the
  interviewer; the OAuth tokens may have rotated.
- **Network call fails** — outbound HTTPS is generally allowed but some
  endpoints might be unreachable. Mention it if you're blocked.

## Heads up

This sandbox is monitored for review purposes:

- Every command you run is logged with timestamp.
- Every prompt you send to Claude or Codex (and their responses) is
  saved.
- A snapshot of your `/workspace/` is taken when the sandbox is
  terminated.
- Your interviewer also has a separate, parallel terminal into this
  same sandbox so they can drop in to help, observe, or take over.
  They can revoke your URL at any time (e.g. when the interview
  ends), at which point your terminal access stops working but the
  interviewer's continues for code review.
- When the sandbox is torn down, a snapshot of `/workspace/`
  (including the local `.git/` history) is saved for the interviewer
  to review.

This is standard for technical interviews. Push your work and don't
worry about it — the goal is to see how you think.

Good luck.
