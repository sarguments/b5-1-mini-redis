"""문자열 키를 이중 연결 리스트 체인에 저장하는 해시맵"""

from doubly_linked_list import DoublyLinkedList


class HashMap:
    """키가 같으면 값을 대체하며, 적재율이 3/4을 넘으면 버킷을 두 배로 늘린다.
    삭제한 체인 노드는 예비 목록에 두었다가 다음 삽입에 다시 쓰고, 확장 때는 노드를 그대로 옮긴다"""

    def __init__(self, capacity=8):
        """양수인 버킷 수를 받아 빈 연결 리스트들로 해시맵을 만든다"""
        if capacity < 1:
            raise ValueError("capacity must be positive")
        self._buckets = [DoublyLinkedList() for _ in range(capacity)]
        self._size = 0
        # 삭제한 노드를 next로 잇는 단방향 예비 목록. 개수는 버킷 수까지만 보관한다.
        self._spare = None
        self._spare_count = 0

    @property
    def capacity(self):
        """현재 할당된 버킷 수를 반환한다"""
        return len(self._buckets)

    @staticmethod
    def _hash(key):
        """UTF-8 바이트를 31진법으로 누산하고 하위 64비트만 사용한다"""
        code = 0
        for byte in key.encode("utf-8"):
            code = (code * 31 + byte) & 0xFFFFFFFFFFFFFFFF
        return code

    def _bucket(self, key):
        """키의 해시를 버킷 수로 나눈 나머지로 해당 버킷을 고른다"""
        return self._buckets[self._hash(key) % self.capacity]

    def _find(self, key):
        """해시 충돌은 버킷 안에서 원래 키를 비교해 해결한다"""
        chain = self._bucket(key)
        # Aa와 BB는 해시가 모두 2112다. 같은 버킷에서도 원래 키가 일치하는 노드까지 따라가야 한다.
        node = chain.head
        while node is not None and node.data[0] != key:
            node = node.next
        return chain, node

    def put(self, key, value):
        """같은 키의 값은 교체하고 새 키는 추가한다. 삽입 후 적재율이 3/4을 넘으면 확장한다"""
        chain, node = self._find(key)
        if node is not None:
            node.data = (key, value)
            return
        if self._spare is not None:
            node, self._spare = self._spare, self._spare.next
            self._spare_count -= 1
            node.data = (key, value)
            chain.attach_front(node)
        else:
            chain.insert_front((key, value))
        self._size += 1
        if 4 * self._size > 3 * self.capacity:
            self._resize()

    def _resize(self):
        """키는 이미 유일하므로 중복 확인 없이 기존 노드를 떼어 새 버킷에 그대로 붙인다"""
        old = self._buckets
        self._buckets = [DoublyLinkedList() for _ in range(2 * len(old))]
        for chain in old:
            while chain.head is not None:
                node = chain.head
                chain.remove_node(node)
                self._bucket(node.data[0]).attach_front(node)

    def get(self, key):
        """키에 저장한 값을 반환한다. 키가 없으면 None이다"""
        _, node = self._find(key)
        return node.data[1] if node is not None else None

    def contains(self, key):
        """값에 관계없이 키가 실제로 있는지 확인한다"""
        _, node = self._find(key)
        return node is not None

    def remove(self, key):
        """키를 제거하고 기존 값을 반환한다. 없으면 None이다"""
        chain, node = self._find(key)
        if node is None:
            return None
        self._size -= 1
        value = chain.remove_node(node)[1]
        if self._spare_count < self.capacity:
            node.data = None
            node.next = self._spare
            self._spare = node
            self._spare_count += 1
        return value

    def keys(self):
        """해시 테이블에 남은 키를 순서 보장 없이 한 번씩 돌려준다"""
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
        """버킷 수가 아닌 실제 저장된 키 개수를 반환한다"""
        return self._size
