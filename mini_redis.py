"""Python 3.8+ 로컬 Mini Redis. python3 mini_redis.py 로 실행한다"""

from time import monotonic_ns

from store import Store


BAD_INTEGER = "(error) ERR value is not an integer or out of range"
OOM = "(error) OOM command not allowed when used_memory > 'maxmemory'"


def tokens(line):
    """공백으로 구분하되 큰따옴표 안의 공백과 이스케이프한 따옴표·역슬래시를 보존한다"""
    i = 0
    n = len(line)
    buffer = None
    while i < n:
        if line[i].isspace():
            i += 1
            continue
        if line[i] != '"':
            start = i
            while i < n and not line[i].isspace():
                i += 1
            yield line[start:i]
            continue

        if buffer is None:
            buffer = [None] * n
        i += 1
        used = 0
        while i < n and line[i] != '"':
            if line[i] == "\\" and i + 1 < n and line[i + 1] in ('"', "\\"):
                i += 1
            buffer[used] = line[i]
            used += 1
            i += 1
        if i == n or (i + 1 < n and not line[i + 1].isspace()):
            raise ValueError("invalid quotes")
        yield "".join(buffer[:used])
        i += 1


def parse_integer(text):
    """부호를 제외한 ASCII 십진수만 허용하고 64비트 정수 범위를 확인한다"""
    digits = text[1:] if text.startswith(("+", "-")) else text
    if not digits.isascii() or not digits.isdecimal():
        return None
    digits = digits.lstrip("0") or "0"
    if len(digits) > 19:
        return None
    value = int(digits)
    if text.startswith("-"):
        value = -value
    return value if -(2 ** 63) <= value < 2 ** 63 else None


def quoted(text):
    """GET과 KEYS의 문자열 표현을 통일한다"""
    return '"' + text.replace("\\", "\\\\").replace('"', '\\"') + '"'


def integer(value):
    """정수 결과에 공통 응답 표시를 붙인다"""
    return f"(integer) {int(value)}"


def command_length(cmd):
    """명령어 자체를 포함한 전체 토큰 수. 알 수 없는 명령은 None이다"""
    if cmd in ("DBSIZE", "KEYS"):
        return 1
    if cmd in ("GET", "DEL", "EXISTS", "INFO", "TTL"):
        return 2
    if cmd in ("SET", "EXPIRE"):
        return 3
    if cmd == "CONFIG":
        return 4
    return None


def memory_reply(db, cmd, parts):
    """CONFIG SET maxmemory와 INFO memory의 하위 명령을 확인하고 처리한다"""
    if cmd == "CONFIG":
        if parts[1].upper() != "SET" or parts[2].upper() != "MAXMEMORY":
            return "(error) ERR expected CONFIG SET maxmemory bytes"
        limit = parse_integer(parts[3])
        if limit is None or limit < 0:
            return BAD_INTEGER
        db.configure(limit)
        return "OK"
    if parts[1].upper() != "MEMORY":
        return "(error) ERR expected INFO memory"
    return (
        f"used_memory:{db.used_memory}\n"
        f"maxmemory:{db.maxmemory}\n"
        f"evicted_keys:{db.evicted_keys}"
    )


class MiniRedis:
    """한 세션의 저장소와 단조 시계를 소유하며 한 줄에 한 번만 시각을 읽는다"""

    def __init__(self, clock_ns=monotonic_ns):
        """한 세션에서 사용할 저장소와 시간 읽기 함수를 준비한다"""
        self.store = Store()
        self.clock_ns = clock_ns

    def execute(self, line):
        """문자열 응답을 반환한다. 빈 줄에는 응답하지 않는다"""
        try:
            parts = tuple(tokens(line))
        except ValueError:
            return "(error) ERR invalid quotes"
        if not parts:
            return None

        cmd = parts[0].upper()
        count = command_length(cmd)
        if count is None:
            return f"(error) ERR unknown command '{parts[0]}'"
        if len(parts) != count:
            return f"(error) ERR wrong number of arguments for '{parts[0]}' command"

        now = self.clock_ns()
        db = self.store
        db.purge_due(now)
        if cmd == "SET":
            return "OK" if db.write(parts[1], parts[2]) else OOM
        if cmd == "GET":
            value = db.read(parts[1])
            return "(nil)" if value is None else quoted(value)
        if cmd == "DEL":
            return integer(db.delete(parts[1]))
        if cmd == "EXISTS":
            return integer(db.entries.contains(parts[1]))
        if cmd == "DBSIZE":
            return integer(db.entries.size())
        if cmd == "KEYS":
            keys = db.entries.keys()
            if not keys:
                return "(empty array)"
            return "\n".join(f"{i}. {quoted(key)}" for i, key in enumerate(keys, 1))
        if cmd == "TTL":
            return integer(db.ttl(parts[1], now))
        if cmd == "EXPIRE":
            seconds = parse_integer(parts[2])
            if seconds is None:
                return BAD_INTEGER
            return integer(db.expire(parts[1], seconds, now))
        return memory_reply(db, cmd, parts)


def main():
    """종료 명령이나 입력 종료까지 동일한 세션에서 명령을 실행한다"""
    app = MiniRedis()
    while True:
        try:
            line = input("mini-redis> ")
        except (EOFError, KeyboardInterrupt):
            break
        if line.strip().lower() in ("exit", "quit"):
            break
        reply = app.execute(line)
        if reply is not None:
            print(reply)


if __name__ == "__main__":
    main()
