#!/usr/bin/env python3
"""Small interactive job-control smoke test using only the Python standard library."""
import os
import pty
import select
import signal
import sys
import time


PROMPT = b"mysh$ "


class Terminal:
    def __init__(self, executable):
        self.pid, self.fd = pty.fork()
        if self.pid == 0:
            os.execv(executable, [executable])
        self.buffer = b""

    def read_until(self, needle, timeout=5):
        end = time.monotonic() + timeout
        while needle not in self.buffer:
            remaining = end - time.monotonic()
            if remaining <= 0:
                raise TimeoutError(f"timed out waiting for {needle!r}; got {self.buffer!r}")
            ready, _, _ = select.select([self.fd], [], [], remaining)
            if not ready:
                continue
            try:
                chunk = os.read(self.fd, 4096)
            except OSError:
                chunk = b""
            if not chunk:
                raise RuntimeError(f"shell exited; output was {self.buffer!r}")
            self.buffer += chunk
        pos = self.buffer.index(needle) + len(needle)
        result, self.buffer = self.buffer[:pos], self.buffer[pos:]
        return result

    def command(self, command, timeout=5):
        os.write(self.fd, command.encode() + b"\n")
        return self.read_until(PROMPT, timeout)

    def close(self):
        try:
            os.write(self.fd, b"exit\n")
            deadline = time.monotonic() + 2
            while time.monotonic() < deadline:
                done, _ = os.waitpid(self.pid, os.WNOHANG)
                if done:
                    return
                time.sleep(0.02)
        except (OSError, ChildProcessError):
            return
        try:
            os.kill(self.pid, signal.SIGKILL)
            os.waitpid(self.pid, 0)
        except (OSError, ChildProcessError):
            pass


def main():
    if len(sys.argv) != 2:
        print("usage: pty_jobs.py path-to-mysh", file=sys.stderr)
        return 2
    executable = os.path.abspath(sys.argv[1])
    term = Terminal(executable)
    try:
        term.read_until(PROMPT)
        os.write(term.fd, b"sleep 10\n")
        term.read_until(b"sleep 10")  # wait until the foreground command has started
        os.write(term.fd, b"\x1a")
        stopped = term.read_until(PROMPT, timeout=4)
        if b"Stopped" not in stopped:
            raise AssertionError(f"expected stopped-job report, got {stopped!r}")

        listed = term.command("jobs")
        if b"Stopped" not in listed:
            raise AssertionError(f"jobs did not list the stopped job: {listed!r}")
        term.command("bg")
        term.command("kill -KILL %1")
        term.command("wait %1")
        print("PASS interactive stop, jobs, bg, kill and wait")
        return 0
    except Exception as exc:
        print(f"FAIL interactive job control: {exc}", file=sys.stderr)
        return 1
    finally:
        term.close()


if __name__ == "__main__":
    raise SystemExit(main())
