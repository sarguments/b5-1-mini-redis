"""최소 항목을 즉시 확인하고 지정한 예약도 취소할 수 있는 이진 힙"""


class _Position:
    """배열에서 위치가 바뀌어도 같은 항목을 가리키는 참조"""

    __slots__ = ("value", "index")

    def __init__(self, value, index):
        """힙 항목의 값과 배열에서의 현재 위치를 기록한다"""
        self.value = value
        self.index = index


class MinHeap:
    """(만료 시각, 키)처럼 비교 가능한 값의 최소 힙"""

    def __init__(self):
        """활성 항목 수가 0인 빈 최소 힙을 만든다"""
        self._items = [None] * 8
        self._size = 0

    def size(self):
        """배열의 용량이 아닌 현재 힙 항목 수를 반환한다"""
        return self._size

    def peek(self):
        """최소 항목의 값을 지우지 않고 확인한다. 비어 있으면 None이다"""
        return self._items[0].value if self._size else None

    def _swap(self, i, j):
        """항목 두 개를 바꾸고 양쪽 위치 참조도 함께 갱신한다"""
        items = self._items
        items[i], items[j] = items[j], items[i]
        # 저장소가 예약 객체를 계속 들고 있으므로 위치도 갱신해야 다음 EXPIRE가 올바른 예약을 취소한다.
        items[i].index, items[j].index = i, j

    def _heapify_up(self, i):
        """부모보다 작은 동안 위로 올린다"""
        while i > 0:
            parent = (i - 1) // 2
            if self._items[parent].value <= self._items[i].value:
                break
            self._swap(i, parent)
            i = parent

    def _heapify_down(self, i):
        """더 작은 자식과 바꾸면서 부모 ≤ 자식을 회복한다"""
        while 2 * i + 1 < self._size:
            child = 2 * i + 1
            right = child + 1
            if right < self._size and self._items[right].value < self._items[child].value:
                child = right
            if self._items[i].value <= self._items[child].value:
                break
            self._swap(i, child)
            i = child

    def push(self, value):
        """배열 끝에 넣고 올린다. 이후 취소에 쓸 참조를 돌려준다"""
        if self._size == len(self._items):
            expanded = [None] * (2 * self._size)
            for i in range(self._size):
                expanded[i] = self._items[i]
            self._items = expanded
        position = _Position(value, self._size)
        self._items[self._size] = position
        self._size += 1
        self._heapify_up(position.index)
        return position

    def pop(self):
        """최소 항목을 제거하고 값을 반환한다. 비어 있으면 None이다"""
        return self.remove(self._items[0]) if self._size else None

    def remove(self, position):
        """빈자리에 마지막 항목을 옮기고 필요한 한 방향으로만 복구한다"""
        i = position.index
        if not 0 <= i < self._size or self._items[i] is not position:
            raise ValueError("position is not in this heap")
        self._size -= 1
        self._swap(i, self._size)
        self._items[self._size] = None
        position.index = -1
        if i < self._size:
            parent = (i - 1) // 2
            if i > 0 and self._items[i].value < self._items[parent].value:
                self._heapify_up(i)
            else:
                self._heapify_down(i)
        return position.value
