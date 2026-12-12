"""실제 실행 파일에 문자열을 보내 사용자 입출력을 검사한다."""

import subprocess
import sys
import unittest
from pathlib import Path


class ReplTests(unittest.TestCase):
    def session(self, script):
        entry = Path(__file__).resolve().parents[1] / "mini_redis.py"
        result = subprocess.run(
            [sys.executable, "-B", str(entry)],
            input=script, encoding="utf-8", capture_output=True, timeout=5,
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(result.stderr, "")
        return result.stdout

    def test_prompt_recovery_and_quit(self):
        self.assertEqual(
            self.session('HELLO\nGET\nSET a "한 글"\nGET a\nQuIt\nGET a\n'),
            "mini-redis> (error) ERR unknown command 'HELLO'\n"
            "mini-redis> (error) ERR wrong number of arguments for 'GET' command\n"
            'mini-redis> OK\nmini-redis> "한 글"\nmini-redis> ',
        )

    def test_exit_eof_and_separate_processes(self):
        self.assertEqual(self.session("SET a b\nexit\nGET a\n"), "mini-redis> OK\nmini-redis> ")
        self.assertEqual(self.session("DBSIZE\n"), "mini-redis> (integer) 0\nmini-redis> ")

    def test_example_through_real_entry_point(self):
        script = (
            'CONFIG SET maxmemory 30\nSET user:1 "Alice"\nSET user:2 "Bob"\n'
            'SET user:3 "Charlie"\nGET user:1\nINFO memory\nquit\n'
        )
        self.assertEqual(
            self.session(script),
            "mini-redis> OK\n" * 4 + "mini-redis> (nil)\n"
            "mini-redis> used_memory:22\nmaxmemory:30\nevicted_keys:1\nmini-redis> ",
        )
