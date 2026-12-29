"""Test the cloud SSH helper with synthetic data, without contacting the Mini."""

import base64
import io
import os
import socket
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

import mini_ssh


def bundle(user=b"tester"):
    public = base64.b64encode(b"\0\0\0\x0bssh-ed25519\0\0\0\x20" + bytes(32))
    label = b"OPENSSH PRIVATE KEY-----"
    key = b"-----BEGIN " + label + b"\nplaceholder\n-----END " + label
    return base64.b64encode(user + b"\nssh-ed25519 " + public + b" comment\n" + key).decode()


class MiniSSHTests(unittest.TestCase):
    def test_invalid_credentials_fail_before_ssh_without_echoing_input(self):
        for value in ("", "not-base64!", bundle(b"-invalid"), bundle()[:-12]):
            with self.subTest(empty=not value), patch.dict(os.environ, {mini_ssh.VARIABLE: value}):
                with self.assertRaises(SystemExit) as error:
                    mini_ssh.credentials()
                if value:
                    self.assertNotIn(value, str(error.exception))

    @unittest.skipUnless(hasattr(os, "memfd_create"), "Linux memory files required")
    def test_pinning_command_and_secret_lifetime(self):
        files = []

        def check_ssh(args, env):
            self.assertNotIn(mini_ssh.VARIABLE, env)
            self.assertNotIn("placeholder", repr(args))
            self.assertIn("StrictHostKeyChecking=yes", args)
            self.assertIn("IdentityAgent=none", args)
            self.assertIn("ForwardAgent=no", args)
            self.assertTrue(any(a.startswith("ProxyCommand=") and "--proxy" in a for a in args))
            self.assertEqual(args[-3:], ["--", "tester@mac-mini", "echo hello"])
            identity = Path(args[args.index("-i") + 1])
            hosts = Path(
                next(a.split("=", 1)[1] for a in args if a.startswith("UserKnownHostsFile="))
            )
            self.assertIn(b"placeholder", identity.read_bytes())
            self.assertTrue(hosts.read_bytes().startswith(b"mac-mini ssh-ed25519 "))
            files.extend([identity, hosts])
            for path in files:
                self.assertEqual(path.stat().st_mode & 0o777, 0o600)
            return Mock(returncode=17)

        with (
            patch.dict(os.environ, {mini_ssh.VARIABLE: bundle()}),
            patch("subprocess.run", side_effect=check_ssh),
        ):
            self.assertEqual(mini_ssh.connect(["echo hello"]), 17)
        self.assertTrue(all(not path.exists() for path in files))

    def test_connect_keeps_ssh_banner_in_same_packet(self):
        client, server = socket.socketpair()
        with (
            server,
            patch("socket.create_connection", return_value=client) as dial,
            patch("sys.stdout", buffer=io.BytesIO()) as output,
            patch("threading.Thread"),
        ):
            server.sendall(b"HTTP/1.1 200 OK\r\n\r\nSSH-2.0-test\r\n")
            server.shutdown(socket.SHUT_WR)
            mini_ssh.proxy()
            dial.assert_called_once_with(("proxy", 8088), timeout=12)
            self.assertTrue(server.recv(256).startswith(b"CONNECT mac-mini:22 HTTP/1.1\r\n"))
            self.assertEqual(output.buffer.getvalue(), b"SSH-2.0-test\r\n")

    def test_proxy_denial_stops_before_relay(self):
        client, server = socket.socketpair()
        with server, patch("socket.create_connection", return_value=client):
            server.sendall(b"HTTP/1.1 403 Forbidden\r\n\r\n")
            with self.assertRaisesRegex(SystemExit, "403"):
                mini_ssh.proxy()
