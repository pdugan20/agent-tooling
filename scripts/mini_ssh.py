#!/usr/bin/env python3
"""Connect from Codex Cloud to the Mini via the managed private TCP proxy."""

import base64
import contextlib
import os
import re
import shlex
import socket
import subprocess
import sys
import threading

HOST = "mac-mini"
VARIABLE = "MINI_SSH_BUNDLE_B64"


def proxy():
    target = HOST + ":22"
    with socket.create_connection(("proxy", 8088), timeout=12) as sock:
        sock.sendall(f"CONNECT {target} HTTP/1.1\r\nHost: {target}\r\n\r\n".encode())
        # Leave the SSH banner in the socket, even if it arrives with the headers.
        header = bytearray()
        while not header.endswith(b"\r\n\r\n"):
            chunk = sock.recv(1)
            if not chunk or len(header) >= 16384:
                raise SystemExit("Incomplete or oversized proxy response")
            header.extend(chunk)
        code = header.split(b"\r\n", 1)[0].split()[1:2]
        if code != [b"200"]:
            raise SystemExit(f"Private TCP proxy refused CONNECT ({code!r})")
        sock.settimeout(None)

        def send():
            try:
                while data := os.read(0, 32768):
                    sock.sendall(data)
                sock.shutdown(socket.SHUT_WR)
            except OSError:
                sock.close()

        threading.Thread(target=send, daemon=True).start()
        while data := sock.recv(32768):
            sys.stdout.buffer.write(data)
            sys.stdout.buffer.flush()


def credentials():
    value = os.environ.pop(VARIABLE, "")
    if not value:
        raise SystemExit(f"Missing {VARIABLE}. Bind it as a personal runtime variable.")
    try:
        user, host_key, key = base64.b64decode(value.strip(), validate=True).split(b"\n", 2)
        key_type, public = host_key.split()[:2]
        if not re.fullmatch(rb"[A-Za-z_][A-Za-z0-9_.-]*", user):
            raise ValueError
        blob = base64.b64decode(public, validate=True)
        if key_type != b"ssh-ed25519" or not (
            blob.startswith(b"\x00\x00\x00\x0bssh-ed25519\x00\x00\x00\x20") and len(blob) == 51
        ):
            raise ValueError
        label = b"OPENSSH PRIVATE KEY-----"
        if not key.startswith(b"-----BEGIN " + label + b"\n") or not key.rstrip().endswith(
            b"-----END " + label
        ):
            raise ValueError
    except ValueError:
        raise SystemExit(f"Invalid {VARIABLE}. Re-export it from the Mini.") from None
    return user.decode(), HOST.encode() + b" ssh-ed25519 " + public + b"\n", key.rstrip() + b"\n"


@contextlib.contextmanager
def memory_file(data):
    # OpenSSH closes inherited descriptors. Use the parent process's fd path.
    with os.fdopen(os.memfd_create("mini-ssh"), "wb") as handle:
        os.fchmod(handle.fileno(), 0o600)
        handle.write(data)
        handle.flush()
        yield f"/proc/{os.getpid()}/fd/{handle.fileno()}"


def connect(command):
    user, known_hosts, key = credentials()
    with memory_file(known_hosts) as hosts, memory_file(key) as identity:
        relay = shlex.join([sys.executable, os.path.realpath(__file__), "--proxy"])
        options = [
            "BatchMode=yes",
            "StrictHostKeyChecking=yes",
            "UpdateHostKeys=no",
            "HostKeyAlgorithms=ssh-ed25519",
            "GlobalKnownHostsFile=/dev/null",
            f"UserKnownHostsFile={hosts}",
            "IdentitiesOnly=yes",
            "IdentityAgent=none",
            "PreferredAuthentications=publickey",
            "ForwardAgent=no",
            "ForwardX11=no",
            "ClearAllForwardings=yes",
            "ConnectTimeout=15",
            f"ProxyCommand={relay}",
        ]
        args = ["ssh", "-F", "/dev/null", "-i", identity]
        for option in options:
            args.extend(["-o", option])
        args.extend(["--", f"{user}@{HOST}", *command])
        env = {k: os.environ[k] for k in ("HOME", "PATH", "TERM", "LANG") if k in os.environ}
        return subprocess.run(args, env=env).returncode


def main():
    if sys.argv[1:] in (["--help"], ["-h"]):
        print("Usage: mini-ssh [remote shell command]  (requires MINI_SSH_BUNDLE_B64)")
        return 0
    try:
        if sys.argv[1:] == ["--proxy"]:
            proxy()
            return 0
        if not hasattr(os, "memfd_create"):
            raise SystemExit("Run mini-ssh on a Linux cloud machine with memfd support.")
        return connect(sys.argv[1:])
    except OSError as exc:
        raise SystemExit(f"mini-ssh: {exc}") from None


if __name__ == "__main__":
    sys.exit(main())
