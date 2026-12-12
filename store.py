"""키, 접근 순서, 만료 시각을 하나의 삭제 경로로 관리한다."""

from doubly_linked_list import DoublyLinkedList
from hash_map import HashMap
from min_heap import MinHeap


SECOND = 1_000_000_000


class _Entry:
    """키를 한 번 찾으면 LRU 노드와 만료 예약을 바로 참조할 수 있다."""

    __slots__ = ("value", "nbytes", "node", "timer")

    def __init__(self, value, nbytes, node):
        self.value = value
        self.nbytes = nbytes
        self.node = node
        self.timer = None

    def cancel_timer(self, timers):
        if self.timer is not None:
            timers.remove(self.timer)
            self.timer = None


class Store:
    """명령을 처리하기 직전에 purge_due(now)를 한 번 호출하는 문자열 저장소."""

    def __init__(self):
        self.entries = HashMap()
        self.recent = DoublyLinkedList()
        self.timers = MinHeap()
        self.used_memory = 0
        self.maxmemory = 0
        self.evicted_keys = 0

    def delete(self, key):
        """직접 삭제, 만료, 용량 제거가 모두 같은 참조와 바이트를 정리한다."""
        entry = self.entries.remove(key)
        if entry is None:
            return False
        self.recent.remove_node(entry.node)
        entry.cancel_timer(self.timers)
        self.used_memory -= entry.nbytes
        return True

    def purge_due(self, now):
        """루트가 미래라면 나머지 항목을 확인할 필요가 없다."""
        while self.timers.size():
            deadline, key = self.timers.peek()
            if deadline > now:
                break
            self.delete(key)

    def _evict(self):
        """최근 사용 목록의 꼬리부터 지우며, 이 경로만 제거 횟수에 반영한다."""
        while self.maxmemory and self.used_memory > self.maxmemory:
            self.delete(self.recent.tail.data)
            self.evicted_keys += 1

    def configure(self, limit):
        self.maxmemory = limit
        self._evict()

    def write(self, key, value):
        """단일 항목의 크기를 먼저 검사해 실패한 덮어쓰기가 상태를 바꾸지 않게 한다."""
        nbytes = len(key.encode("utf-8")) + len(value.encode("utf-8"))
        if self.maxmemory and nbytes > self.maxmemory:
            return False
        entry = self.entries.get(key)
        if entry is None:
            node = self.recent.insert_front(key)
            self.entries.put(key, _Entry(value, nbytes, node))
        else:
            entry.cancel_timer(self.timers)
            self.used_memory -= entry.nbytes
            entry.value, entry.nbytes = value, nbytes
            self.recent.move_to_front(entry.node)
        self.used_memory += nbytes
        self._evict()
        return True

    def read(self, key):
        """조회에 성공한 키만 최근 사용 목록의 맨 앞으로 옮긴다."""
        entry = self.entries.get(key)
        if entry is None:
            return None
        self.recent.move_to_front(entry.node)
        return entry.value

    def expire(self, key, seconds, now):
        """양수이면 이전 예약을 바꾸고, 0 이하면 즉시 지운다."""
        if seconds <= 0:
            return self.delete(key)
        entry = self.entries.get(key)
        if entry is None:
            return False
        entry.cancel_timer(self.timers)
        entry.timer = self.timers.push((now + seconds * SECOND, key))
        return True

    def ttl(self, key, now):
        """없는 키는 -2, 무기한 키는 -1, 나머지는 남은 초를 내림한다."""
        entry = self.entries.get(key)
        if entry is None:
            return -2
        if entry.timer is None:
            return -1
        deadline, _ = entry.timer.value
        return (deadline - now) // SECOND
