"""B5-1 자료구조 계약. 표준 내장 매핑이나 힙을 정답으로 사용하지 않는다."""

import unittest

from doubly_linked_list import DoublyLinkedList
from hash_map import HashMap
from min_heap import MinHeap


class ListTests(unittest.TestCase):
    def test_empty_and_singleton(self):
        line = DoublyLinkedList()
        self.assertIsNone(line.remove_front())
        self.assertIsNone(line.remove_back())
        for insert, remove in (
            (line.insert_front, line.remove_back),
            (line.insert_back, line.remove_front),
        ):
            node = insert("only")
            self.assertIs(line.head, node)
            self.assertIs(line.tail, node)
            self.assertEqual(remove(), "only")
            self.assertIsNone(line.head)
            self.assertIsNone(line.tail)

    def test_move_preserves_identity_and_neighbors(self):
        line = DoublyLinkedList()
        b = line.insert_back("b")
        c = line.insert_back("c")
        a = line.insert_front("a")
        self.assertIs(a.next, b)
        self.assertIs(c.prev, b)
        self.assertEqual(c.data, "c")
        for node in (c, c, a, b):
            line.move_to_front(node)
            self.assertIs(line.head, node)
            self.assertIsNone(node.prev)
            self.assertIsNone(line.tail.next)
        self.assertIs(b.next, a)
        self.assertIs(a.prev, b)
        self.assertIs(a.next, c)
        self.assertIs(c.prev, a)
        self.assertEqual(line.remove_node(a), "a")
        self.assertIsNone(a.prev)
        self.assertIsNone(a.next)
        self.assertIs(b.next, c)
        self.assertIs(c.prev, b)
        self.assertEqual(line.remove_back(), "c")
        self.assertEqual(line.remove_front(), "b")

    def test_wrong_list_or_repeated_removal_is_rejected(self):
        line = DoublyLinkedList()
        other = DoublyLinkedList()
        node = line.insert_front("live")
        with self.assertRaises(ValueError):
            other.remove_node(node)
        self.assertEqual(line.remove_node(node), "live")
        with self.assertRaises(ValueError):
            line.move_to_front(node)
        self.assertIs(other.attach_front(node), node)
        self.assertIs(other.head, node)
        with self.assertRaises(ValueError):
            line.attach_front(node)


class HashMapTests(unittest.TestCase):
    def test_missing_and_none_are_distinct(self):
        table = HashMap()
        self.assertEqual(table.size(), 0)
        self.assertIsNone(table.get("x"))
        self.assertIsNone(table.remove("x"))
        table.put("x", None)
        self.assertTrue(table.contains("x"))
        self.assertFalse(table.contains("X"))
        self.assertEqual(table.keys(), ["x"])

    def test_collision_and_removal_do_not_lose_neighbors(self):
        table = HashMap(8)
        # 65*31 + 97 == 66*31 + 66
        self.assertEqual(table._hash("Aa"), table._hash("BB"))
        table.put("Aa", "alpha")
        table.put("BB", "beta")
        table.put("Aa", "updated")
        self.assertEqual(table.size(), 2)
        self.assertEqual(table.remove("BB"), "beta")
        self.assertEqual(table.get("Aa"), "updated")
        self.assertFalse(table.contains("BB"))
        self.assertEqual(table.keys(), ["Aa"])

    def test_resize_only_after_threshold_and_rehash(self):
        table = HashMap(4)
        for key in ("Aa", "BB", "한글"):
            table.put(key, key)
        self.assertEqual(table.capacity, 4)
        table.put("BB", "BB")
        self.assertEqual(table.capacity, 4)
        table.put("", "")
        self.assertEqual(table.capacity, 8)
        for i in range(500):
            table.put(str(i), i)
        for i in range(500):
            self.assertEqual(table.get(str(i)), i)
        for i in range(0, 500, 2):
            self.assertEqual(table.remove(str(i)), i)
        self.assertEqual(table.size(), 254)
        expected = ["Aa", "BB", "한글", ""] + [str(i) for i in range(1, 500, 2)]
        self.assertEqual(sorted(table.keys()), sorted(expected))
        for key in ("Aa", "BB", "한글", ""):
            self.assertEqual(table.get(key), key)

    def test_resize_and_removal_reuse_chain_nodes(self):
        table = HashMap(4)
        table.put("a", 1)
        moved = table._find("a")[1]
        for key in ("b", "c", "d"):
            table.put(key, key)
        self.assertEqual(table.capacity, 8)
        self.assertIs(table._find("a")[1], moved)
        self.assertEqual(table.remove("a"), 1)
        self.assertIsNone(moved.data)
        table.put("e", 5)
        self.assertIs(table._find("e")[1], moved)
        self.assertEqual(table.get("e"), 5)
        self.assertFalse(table.contains("a"))


class HeapTests(unittest.TestCase):
    def test_empty_and_equal_deadlines(self):
        heap = MinHeap()
        self.assertIsNone(heap.pop())
        self.assertIsNone(heap.peek())
        for pair in ((5, "b"), (3, "z"), (5, "a"), (5, "a")):
            heap.push(pair)
        for n, pair in enumerate(((3, "z"), (5, "a"), (5, "a"), (5, "b"))):
            self.assertEqual(heap.size(), 4 - n)
            self.assertEqual(heap.peek(), pair)
            self.assertEqual(heap.pop(), pair)
        self.assertEqual(heap.size(), 0)

    def test_remove_by_reference_after_many_swaps(self):
        heap = MinHeap()
        pairs = [((i * 71) % 13, str(i)) for i in range(170)]
        refs = [heap.push(pair) for pair in pairs]
        for index in range(0, 170, 3):
            self.assertEqual(heap.remove(refs[index]), pairs[index])
        survivors = sorted(pair for i, pair in enumerate(pairs) if i % 3)
        self.assertEqual(heap.size(), len(survivors))
        self.assertEqual([heap.pop() for _ in survivors], survivors)
        self.assertIsNone(heap.peek())

    def test_stale_or_foreign_position_cannot_delete_a_timer(self):
        heap = MinHeap()
        item = heap.push((3, "a"))
        other = MinHeap()
        other.push((2, "b"))
        with self.assertRaises(ValueError):
            other.remove(item)
        self.assertEqual(heap.pop(), (3, "a"))
        heap.push((4, "a"))
        with self.assertRaises(ValueError):
            heap.remove(item)
        self.assertEqual(heap.peek(), (4, "a"))
        self.assertEqual(other.peek(), (2, "b"))
