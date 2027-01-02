import threading

import pandas as pd
import pytest

from app.errors import DatasetNotFound
from app.store import DatasetStore


class Clock:
    def __init__(self):
        self.t = 0.0

    def __call__(self):
        return self.t


def add(store, name="a.csv"):
    return store.add(
        filename=name, fmt="csv", raw=pd.DataFrame({"x": [1]}), column_mapping={}, warnings=[]
    )


def test_add_get_delete():
    s = DatasetStore(60, 5)
    ds = add(s)
    assert s.get(ds.id) is ds and ds.status == "uploaded" and ds.row_count == 1
    s.delete(ds.id)
    with pytest.raises(DatasetNotFound):
        s.get(ds.id)
    with pytest.raises(DatasetNotFound):
        s.delete(ds.id)


def test_set_clean_changes_status():
    s = DatasetStore(60, 5)
    ds = add(s)
    s.set_clean(ds.id, pd.DataFrame({"x": [1, 2]}), {"rows_after": 2})
    assert (
        ds.status == "cleaned"
        and ds.cleaned_row_count == 2
        and ds.cleaning_report == {"rows_after": 2}
    )


def test_ttl_expiry_uses_last_access():
    clock = Clock()
    s = DatasetStore(10, 5, clock)
    ds = add(s)
    clock.t = 8
    s.get(ds.id)  # refreshes the timer
    clock.t = 15
    assert s.get(ds.id) is ds
    clock.t = 30
    with pytest.raises(DatasetNotFound):
        s.get(ds.id)
    assert s.list() == []


def test_capacity_evicts_least_recently_used():
    clock = Clock()
    s = DatasetStore(1000, 2, clock)
    a = add(s, "a")
    clock.t = 1
    b = add(s, "b")
    clock.t = 2
    s.get(a.id)
    clock.t = 3
    c = add(s, "c")
    ids = {d.id for d in s.list()}
    assert ids == {a.id, c.id} and b.id not in ids


def test_list_is_newest_first_and_thread_safe():
    s = DatasetStore(1000, 500)
    threads = [threading.Thread(target=lambda: [add(s) for _ in range(20)]) for _ in range(5)]
    [t.start() for t in threads]
    [t.join() for t in threads]
    items = s.list()
    assert len(items) == 100
    assert all(items[i].created_at >= items[i + 1].created_at for i in range(len(items) - 1))
