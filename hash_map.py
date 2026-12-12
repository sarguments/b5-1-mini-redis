"""문자열 키를 이중 연결 리스트 체인에 저장하는 해시맵."""

from doubly_linked_list import DoublyLinkedList


class HashMap:
    """키가 같으면 값을 대체하며, 적재율이 3/4을 넘으면 버킷을 두 배로 늘린다."""

    def __init__(self, capacity=8):
        if capacity < 1:
            raise ValueError("capacity must be positive")
        self._buckets = [DoublyLinkedList() for _ in range(capacity)]
        self._size = 0

    @property
    def capacity(self):
        return len(self._buckets)

    @staticmethod
    def _hash(key):
        """UTF-8 바이트를 31진법으로 누산하고 하위 64비트만 사용한다."""
        code = 0
        for byte in key.encode("utf-8"):
            code = (code * 31 + byte) & 0xFFFFFFFFFFFFFFFF
        return code

    def _bucket(self, key):
        return self._buckets[self._hash(key) % self.capacity]

    def _find(self, key):
        """해시 충돌은 버킷 안에서 원래 키를 비교해 해결한다."""
        chain = self._bucket(key)
        node = chain.head
        while node is not None and node.data[0] != key:
            node = node.next
        return chain, node

    def put(self, key, value):
        chain, node = self._find(key)
        if node is not None:
            node.data = (key, value)
            return
        chain.insert_front((key, value))
        self._size += 1
        if 4 * self._size > 3 * self.capacity:
            self._resize()

    def _resize(self):
        """키는 이미 유일하므로 중복 확인 없이 새 버킷에 옮긴다."""
        old = self._buckets
        self._buckets = [DoublyLinkedList() for _ in range(2 * len(old))]
        for chain in old:
            while chain.head is not None:
                pair = chain.remove_front()
                self._bucket(pair[0]).insert_front(pair)

    def get(self, key):
        _, node = self._find(key)
        return node.data[1] if node is not None else None

    def contains(self, key):
        _, node = self._find(key)
        return node is not None

    def remove(self, key):
        chain, node = self._find(key)
        if node is None:
            return None
        self._size -= 1
        return chain.remove_node(node)[1]

    def keys(self):
        """해시 테이블에 남은 키를 순서 보장 없이 한 번씩 돌려준다."""
        result = [None] * self._size
        i = 0
        for chain in self._buckets:
            node = chain.head
            while node is not None:
                result[i] = node.data[0]
                i += 1
                node = node.next
        return result

    def size(self):
        return self._size
