from types import SimpleNamespace

from klayout_live_bridge.operations_files import _contains


class Cell:
    def __init__(self, index):
        self.index = index
        self.children = []

    def each_child_cell(self):
        return iter(self.children)


class Layout:
    def cell(self, index):
        return index


def test_cycle_guard_rejects_self_and_ancestor_but_allows_repeat_child():
    top, child, other = Cell(0), Cell(1), Cell(2)
    top.children.append(child)
    assert _contains(SimpleNamespace(cell=lambda index: index), top, child)
    assert not _contains(SimpleNamespace(cell=lambda index: index), child, top)
    assert _contains(SimpleNamespace(cell=lambda index: index), top, top)
    assert not _contains(SimpleNamespace(cell=lambda index: index), other, child)
