#!/usr/bin/env python3
"""Black-box regression tests for mysh. Run: python3 tests/test_shell.py ./mysh"""
import os
import subprocess
import sys
import tempfile


class Suite:
    def __init__(self, executable):
        self.executable = os.path.abspath(executable)
        self.passed = 0
        self.failed = 0

    def run(self, name, command, *, code=0, stdout=None, stderr=None, dump=None):
        args = [self.executable]
        if dump:
            args.append(dump)
        args += ["-c", command]
        try:
            p = subprocess.run(args, text=True, capture_output=True, timeout=5)
            problems = []
            if p.returncode != code:
                problems.append(f"status: expected {code}, got {p.returncode}")
            if stdout is not None and p.stdout != stdout:
                problems.append(f"stdout: expected {stdout!r}, got {p.stdout!r}")
            if stderr is not None and p.stderr != stderr:
                problems.append(f"stderr: expected {stderr!r}, got {p.stderr!r}")
        except subprocess.TimeoutExpired:
            problems = ["timed out after 5 seconds"]
            p = None
        if problems:
            self.failed += 1
            print(f"FAIL {name}: " + "; ".join(problems))
            if p:
                if p.stdout:
                    print(f"  stdout: {p.stdout!r}")
                if p.stderr:
                    print(f"  stderr: {p.stderr!r}")
        else:
            self.passed += 1
            print(f"PASS {name}")

    def finish(self):
        print(f"\n{self.passed} passed, {self.failed} failed")
        return 1 if self.failed else 0


def main():
    if len(sys.argv) != 2:
        print("usage: test_shell.py path-to-mysh", file=sys.stderr)
        return 2
    t = Suite(sys.argv[1])

    t.run("echo arguments", "echo alpha beta", stdout="alpha beta\n")
    t.run("echo -n", "echo -n alpha", stdout="alpha")
    t.run("quoted words and empty argument", "echo \"a b\" '' c", stdout="a b  c\n")
    t.run("pipeline", "echo hello | cat", stdout="hello\n")
    t.run("and/or short circuit", "false && echo no; true || echo no; echo yes",
          stdout="yes\n")
    t.run("sequence status", "false; true", code=0)
    t.run("external failure status", "false", code=1)
    t.run("comment", "echo before # ignored\necho after", stdout="before\nafter\n")
    t.run("token dump", "echo 'a b' | cat", dump="--dump-tokens",
          stdout='WORD "echo"\nWORD "a b"\nPIPE\nWORD "cat"\nEND\n')
    t.run("AST precedence", "echo a | cat && echo b", dump="--dump-ast",
          stdout=('and &&\n  pipeline |\n    simple "echo" "a"\n'
                  '    simple "cat"\n  simple "echo" "b"\n'))
    t.run("incomplete pipeline at EOF", "echo x |", code=2,
          stderr="mysh: syntax error: unexpected end of file\n")
    t.run("unclosed quote at EOF", "echo 'x", code=2,
          stderr="mysh: syntax error: unexpected EOF while looking for matching `''\n")

    with tempfile.TemporaryDirectory(prefix="mysh-tests-") as tmp:
        path = os.path.join(tmp, "out.txt")
        cmd = f"echo first > '{path}'; echo second >> '{path}'; cat < '{path}'"
        t.run("truncate, append and input redirection", cmd,
              stdout="first\nsecond\n")
        t.run("failed redirection status", "echo x > /no/such/mysh-test-dir/out", code=1)

    return t.finish()


if __name__ == "__main__":
    raise SystemExit(main())
