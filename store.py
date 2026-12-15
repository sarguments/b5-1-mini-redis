"""키, 접근 순서, 만료 시각을 하나의 삭제 경로로 관리한다"""

from doubly_linked_list import DoublyLinkedList
from hash_map import HashMap
from min_heap import MinHeap


SECOND = 1_000_000_000


class _Entry:
    """키를 한 번 찾으면 LRU 노드와 만료 예약을 바로 참조할 수 있다"""

    __slots__ = ("value", "nbytes", "node", "timer")

    def __init__(self, value, nbytes, node):
        """값과 저장 바이트 수를 기록하고 만료·최근 사용 참조를 초기화한다"""
        self.value = value
        self.nbytes = nbytes
        self.node = node
        self.timer = None

    def cancel_timer(self, timers):
        """등록된 만료 예약을 힙에서 없애고 항목의 만료 정보도 지운다"""
        if self.timer is not None:
            timers.remove(self.timer)
            self.timer = None


class Store:
    """명령을 처리하기 직전에 purge_due(now)를 한 번 호출하는 문자열 저장소"""

    def __init__(self):
        """빈 해시맵과 최근 사용 목록, 만료 힙을 만들고 메모리 계수를 초기화한다"""
        self.entries = HashMap()
        self.recent = DoublyLinkedList()
        self.timers = MinHeap()
        self.used_memory = 0
        self.maxmemory = 0
        self.evicted_keys = 0

    def delete(self, key):
        """직접 삭제, 만료, 용량 제거가 모두 같은 참조와 바이트를 정리한다"""
        entry = self.entries.remove(key)
        if entry is None:
            return False
        self.recent.remove_node(entry.node)
        entry.cancel_timer(self.timers)
        self.used_memory -= entry.nbytes
        return True

    def purge_due(self, now):
        """만료 시각이 현재 시각과 같거나 앞선 키를 지운다. 가장 이른 만료 시각도 아직 남아 있으면 멈춘다"""
        while self.timers.size():
            deadline, key = self.timers.peek()
            # 최소 힙의 맨 앞이 아직 유효하면 나머지 예약도 모두 미래다.
            if deadline > now:
                break
            self.delete(key)

    def _evict(self):
        """최근 사용 목록의 꼬리부터 지우며, 이 경로만 제거 횟수에 반영한다"""
        while self.maxmemory and self.used_memory > self.maxmemory:
            self.delete(self.recent.tail.data)
            self.evicted_keys += 1

    def configure(self, limit):
        """용량 제한을 바꾸고, 한도를 넘으면 가장 오랫동안 사용하지 않은 키부터 제거한다"""
        self.maxmemory = limit
        self._evict()

    def write(self, key, value):
        """단일 항목의 크기를 먼저 검사해 실패한 덮어쓰기가 상태를 바꾸지 않게 한다"""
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
        """조회에 성공한 키만 최근 사용 목록의 맨 앞으로 옮긴다"""
        entry = self.entries.get(key)
        if entry is None:
            return None
        # 해시맵에서 찾은 항목이 이중 연결 리스트의 노드를 가리킨다. 키를 다시 찾지 않고 앞뒤 연결만 바꾼다.
        self.recent.move_to_front(entry.node)
        return entry.value

    def expire(self, key, seconds, now):
        """양수이면 이전 예약을 바꾸고, 0 이하면 즉시 지운다"""
        if seconds <= 0:
            return self.delete(key)
        entry = self.entries.get(key)
        if entry is None:
            return False
        entry.cancel_timer(self.timers)
        entry.timer = self.timers.push((now + seconds * SECOND, key))
        return True

    def ttl(self, key, now):
        """없는 키는 -2, 무기한 키는 -1, 나머지는 남은 초를 내림한다"""
        entry = self.entries.get(key)
        if entry is None:
            return -2
        if entry.timer is None:
            return -1
        deadline, _ = entry.timer.value
        return (deadline - now) // SECOND
