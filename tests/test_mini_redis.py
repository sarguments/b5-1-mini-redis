"""명령·정책 수용 검사. 가짜 시계로 만료 경계를 정확히 재현한다."""

import unittest

from mini_redis import MiniRedis


OOM = "(error) OOM command not allowed when used_memory > 'maxmemory'"
BAD_INTEGER = "(error) ERR value is not an integer or out of range"
SECOND = 1_000_000_000


class Commands(unittest.TestCase):
    def setUp(self):
        self.now = 100 * SECOND
        self.app = MiniRedis(clock_ns=lambda: self.now)

    def reply(self, line, expected):
        self.assertEqual(self.app.execute(line), expected, line)

    def integer(self, line, n):
        self.reply(line, "(integer) " + str(n))

    def ok(self, *lines):
        for line in lines:
            self.reply(line, "OK")

    def info(self, used, limit, evicted):
        self.reply(
            "INFO memory",
            f"used_memory:{used}\nmaxmemory:{limit}\nevicted_keys:{evicted}",
        )


class StringTests(Commands):
    def test_lifecycle_and_case_sensitivity(self):
        self.integer("DBSIZE", 0)
        self.reply("KEYS", "(empty array)")
        self.reply("GET User", "(nil)")
        self.ok("sEt User Alice", "SET user Bob", 'SET User "Alice B"')
        self.integer("EXISTS User", 1)
        self.integer("DBSIZE", 2)
        self.reply("gEt User", '"Alice B"')
        self.reply("GET user", '"Bob"')
        keys = self.app.execute("KEYS").splitlines()
        self.assertEqual([key[:3] for key in keys], ["1. ", "2. "])
        self.assertEqual(sorted(key[3:] for key in keys), ['"User"', '"user"'])
        self.integer("DEL user", 1)
        self.integer("DEL user", 0)
        self.integer("EXISTS user", 0)
        self.reply("GET user", "(nil)")
        self.reply("KEYS", '1. "User"')

    def test_quotes_backslash_and_empty_fields(self):
        self.ok('SET "" ""', r'SET "key name" "a \"quote\" \\ path"')
        self.reply('GET ""', '""')
        self.reply('GET "key name"', r'"a \"quote\" \\ path"')
        self.integer("DBSIZE", 2)
        self.integer('DEL ""', 1)
        self.reply("KEYS", '1. "key name"')

    def test_blank_line_is_ignored(self):
        self.reply("   \t", None)


class ErrorTests(Commands):
    def test_wrong_arity_and_unknown(self):
        self.reply("HELLO", "(error) ERR unknown command 'HELLO'")
        for line in (
            "GET", "GET a b", "SET k", "SET k a b", "DEL", "EXISTS",
            "DBSIZE x", "KEYS *", "CONFIG SET maxmemory", "INFO",
            "EXPIRE a", "TTL a b",
        ):
            cmd = line.split()[0]
            self.reply(line, f"(error) ERR wrong number of arguments for '{cmd}' command")
        for line in ("CONFIG SET maxclients 5", "CONFIG GET maxmemory 5", "INFO clients"):
            self.assertTrue(self.app.execute(line).startswith("(error) ERR"))
        self.integer("DBSIZE", 0)

    def test_bad_quotes_do_not_mutate_state(self):
        self.ok("SET a old")
        self.assertTrue(self.app.execute('SET a "new').startswith("(error) ERR"))
        self.reply("GET a", '"old"')

    def test_integer_grammar_range_and_no_side_effects(self):
        self.ok("config set MAXMEMORY 12", "SET a old")
        self.integer("EXPIRE a 3", 1)
        self.reply("CONFIG SET maxmemory -1", BAD_INTEGER)
        for bad in (
            "abc", "2_0", "1.5", "0x10", "١", '""', '" 2"', "+", "--2",
            "9223372036854775808", "-9223372036854775809", "9" * 5000,
        ):
            self.reply("CONFIG SET maxmemory " + bad, BAD_INTEGER)
            self.reply("EXPIRE a " + bad, BAD_INTEGER)
        self.integer("TTL a", 3)
        self.info(4, 12, 0)
        self.integer("EXPIRE a +2", 1)
        self.integer("TTL a", 2)


class MemoryTests(Commands):
    def test_utf8_replacement_and_delete(self):
        self.info(0, 0, 0)
        self.ok("SET 키 🐱")
        self.info(7, 0, 0)
        self.ok("SET 키 가")
        self.info(6, 0, 0)
        self.integer("DEL 키", 1)
        self.info(0, 0, 0)

    def test_example_byte_count(self):
        self.ok("CONFIG SET maxmemory 30", 'SET user:1 "Alice"',
                'SET user:2 "Bob"', 'SET user:3 "Charlie"')
        self.reply("GET user:1", "(nil)")
        self.info(22, 30, 1)
        self.integer("DBSIZE", 2)

    def test_successful_get_and_overwrite_refresh_lru(self):
        self.ok("CONFIG SET maxmemory 4", "SET a 1", "SET b 2")
        self.reply("GET a", '"1"')
        self.ok("SET c 3")
        self.reply("GET b", "(nil)")
        self.ok("SET a 4", "SET d 5")
        self.reply("GET c", "(nil)")
        self.reply("GET a", '"4"')
        self.info(4, 4, 2)

    def test_metadata_commands_do_not_touch_lru(self):
        self.ok("CONFIG SET maxmemory 4", "SET a 1", "SET b 2")
        self.integer("EXISTS a", 1)
        self.integer("EXPIRE a 10", 1)
        self.integer("TTL a", 10)
        self.app.execute("KEYS")
        self.integer("DBSIZE", 2)
        self.reply("GET unknown", "(nil)")
        self.ok("SET c 3")
        self.reply("GET a", "(nil)")
        self.info(4, 4, 1)

    def test_failed_replacement_is_atomic_and_does_not_refresh_lru(self):
        self.ok("CONFIG SET maxmemory 4", "SET a 1", "SET b 2")
        self.integer("EXPIRE a 3", 1)
        self.reply("SET a 1234", OOM)
        self.reply("SET long 1234", OOM)
        self.integer("TTL a", 3)
        self.info(4, 4, 0)
        self.ok("SET c 3")
        self.reply("GET a", "(nil)")
        self.reply("GET b", '"2"')
        self.info(4, 4, 1)
        self.reply("SET b 1234", OOM)
        self.reply("GET b", '"2"')

    def test_multi_eviction_limit_changes_and_unlimited(self):
        self.ok("CONFIG SET maxmemory 6", "SET a 1", "SET b 2", "SET c 3")
        self.info(6, 6, 0)
        self.ok("SET x 12345")
        self.info(6, 6, 3)
        self.reply("KEYS", '1. "x"')
        self.ok("CONFIG SET maxmemory 1")
        self.info(0, 1, 4)
        self.ok("CONFIG SET maxmemory 0", "SET long 123456")
        self.info(10, 0, 4)


class ExpirationTests(Commands):
    def test_absent_and_persistent(self):
        self.integer("TTL key", -2)
        self.integer("EXPIRE key 1", 0)
        self.ok("SET key test")
        self.integer("TTL key", -1)

    def test_deadline_minus_one_nanosecond_then_exact_boundary(self):
        self.ok("SET a test")
        self.integer("EXPIRE a 3", 1)
        self.integer("TTL a", 3)
        self.now += 1
        self.integer("TTL a", 2)
        self.now += 3 * SECOND - 2
        self.integer("TTL a", 0)
        self.reply("GET a", '"test"')
        self.now += 1
        self.reply("GET a", "(nil)")
        self.integer("TTL a", -2)
        self.info(0, 0, 0)

    def test_zero_and_negative_remove_immediately(self):
        for seconds in ("0", "-1", "-9223372036854775808"):
            self.ok("SET a x")
            self.integer("EXPIRE a 50", 1)
            self.integer("EXPIRE a " + seconds, 1)
            self.integer("EXISTS a", 0)
            self.integer("EXPIRE a " + seconds, 0)
            self.info(0, 0, 0)

    def test_overwrite_delete_and_replace_timer(self):
        self.ok("SET a 1", "SET b 2", "SET c 3")
        for key in "abc":
            self.integer("EXPIRE " + key + " 2", 1)
        self.integer("EXPIRE c 5", 1)
        self.integer("DEL b", 1)
        self.ok("SET a new", "SET b new")
        self.assertEqual(self.app.store.timers.size(), 1)
        self.now += 2 * SECOND
        self.integer("TTL a", -1)
        self.integer("TTL b", -1)
        self.integer("TTL c", 3)
        self.integer("DBSIZE", 3)
        self.integer("EXPIRE c 1", 1)
        self.now += SECOND
        self.integer("EXISTS c", 0)
        self.assertEqual(self.app.store.timers.size(), 0)

    def test_first_operation_after_expiry(self):
        for cmd, expected in (
            ("GET a", "(nil)"), ("DEL a", "(integer) 0"),
            ("EXISTS a", "(integer) 0"), ("DBSIZE", "(integer) 0"),
            ("KEYS", "(empty array)"), ("TTL a", "(integer) -2"),
            ("EXPIRE a 3", "(integer) 0"),
            ("INFO memory", "used_memory:0\nmaxmemory:0\nevicted_keys:0"),
        ):
            self.ok("SET a yes")
            self.integer("EXPIRE a 2", 1)
            self.now += 2 * SECOND
            self.reply(cmd, expected)


class InteractionTests(Commands):
    def test_expiry_before_budget_never_costs_a_live_key(self):
        self.ok("CONFIG SET maxmemory 4", "SET a 1", "SET b 2")
        self.integer("EXPIRE b 2", 1)
        self.now += 2 * SECOND
        self.ok("SET c 3")
        self.reply("GET a", '"1"')
        self.reply("GET b", "(nil)")
        self.info(4, 4, 0)

    def test_evicted_timer_cannot_delete_reused_key(self):
        self.ok("CONFIG SET maxmemory 4", "SET a 1", "SET b 2")
        self.integer("EXPIRE a 3", 1)
        self.ok("SET c 3", "SET a 4")
        self.assertEqual(self.app.store.timers.size(), 0)
        self.now += 4 * SECOND
        self.reply("GET a", '"4"')
        self.info(4, 4, 2)

    def test_simultaneous_expiry_and_renewal_after_map_growth(self):
        for i in range(200):
            self.ok(f"SET k{i} v")
            self.integer(f"EXPIRE k{i} 3", 1)
        for i in range(0, 200, 2):
            self.integer(f"EXPIRE k{i} 5", 1)
        self.assertEqual(self.app.store.timers.size(), 200)
        self.now += 3 * SECOND
        self.integer("DBSIZE", 100)
        self.assertEqual(self.app.store.timers.size(), 100)
        self.info(sum(len(f"k{i}v") for i in range(0, 200, 2)), 0, 0)
        self.now += 2 * SECOND
        self.reply("KEYS", "(empty array)")
        self.info(0, 0, 0)
        self.assertEqual(self.app.store.timers.size(), 0)
