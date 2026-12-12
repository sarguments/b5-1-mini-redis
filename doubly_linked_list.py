"""양 끝과 이미 찾은 노드만 조작하는 이중 연결 리스트."""


class Node:
    """데이터, 인접 노드, 소속 리스트를 함께 보관한다."""

    __slots__ = ("data", "prev", "next", "_owner")

    def __init__(self, data, owner):
        self.data = data
        self.prev = None
        self.next = None
        self._owner = owner


class DoublyLinkedList:
    """삽입은 노드 참조를 돌려주고 삭제는 데이터 또는 None을 돌려준다."""

    def __init__(self):
        self.head = None
        self.tail = None

    def _link(self, left, node, right):
        """두 이웃 사이에 연결한다. 없는 이웃은 리스트의 경계다."""
        node.prev, node.next = left, right
        if left is None:
            self.head = node
        else:
            left.next = node
        if right is None:
            self.tail = node
        else:
            right.prev = node
        return node

    def insert_front(self, data):
        return self._link(None, Node(data, self), self.head)

    def insert_back(self, data):
        return self._link(self.tail, Node(data, self), None)

    def _unlink(self, node):
        """탐색 없이 양쪽 이웃을 이어 주고, 노드의 링크를 끊는다."""
        if node._owner is not self:
            raise ValueError("node is not in this list")
        if node.prev is None:
            self.head = node.next
        else:
            node.prev.next = node.next
        if node.next is None:
            self.tail = node.prev
        else:
            node.next.prev = node.prev
        node.prev = node.next = None

    def remove_node(self, node):
        self._unlink(node)
        node._owner = None
        return node.data

    def remove_front(self):
        return self.remove_node(self.head) if self.head is not None else None

    def remove_back(self):
        return self.remove_node(self.tail) if self.tail is not None else None

    def move_to_front(self, node):
        """노드 자체를 옮겨 외부에 저장된 참조를 유지한다."""
        if node is not self.head:
            self._unlink(node)
            self._link(None, node, self.head)
