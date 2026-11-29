from survey_guard.cache import SqliteResponseCache
from concurrent.futures import ThreadPoolExecutor


def test_sqlite_cache_roundtrip(tmp_path):
    cache = SqliteResponseCache(tmp_path / "responses.sqlite3")
    key = cache.key({"model": "test", "prompt": "hello"})
    assert cache.get(key) is None
    cache.put(key, '{"ok":true}')
    assert cache.get(key) == '{"ok":true}'
    assert key == cache.key({"prompt": "hello", "model": "test"})


def test_sqlite_cache_initializes_safely_from_multiple_workers(tmp_path):
    path = tmp_path / "shared.sqlite3"

    def initialize(index):
        cache = SqliteResponseCache(path)
        key = cache.key({"index": index})
        cache.put(key, str(index))
        return cache.get(key)

    with ThreadPoolExecutor(max_workers=4) as executor:
        assert list(executor.map(initialize, range(8))) == [str(i) for i in range(8)]

