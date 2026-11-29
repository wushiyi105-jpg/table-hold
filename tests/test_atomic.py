"""同进程并发占桌：SQLite 写事务里只能有一个赢家。"""
from concurrent.futures import ThreadPoolExecutor
from threading import Barrier

from table_hold.app import service
from table_hold.domain.board import BoardError


def test_concurrent_seat_same_table_only_one_wins():
    service.act("reset")
    first = service.act("register", name="并发甲", size="2", note="", need_chair=False)["party_id"]
    second = service.act("register", name="并发乙", size="2", note="", need_chair=False)["party_id"]
    barrier = Barrier(2)

    def seat(party_id: str):
        barrier.wait()
        try:
            result = service.act("seat", party_id=party_id, table_ids="T1")
            return ("ok", result.get("record_id"))
        except BoardError as exc:
            return ("rejected", str(exc))

    with ThreadPoolExecutor(max_workers=2) as pool:
        outcomes = list(pool.map(seat, [first, second]))

    assert sorted(kind for kind, _ in outcomes) == ["ok", "rejected"]
    rejected = next(text for kind, text in outcomes if kind == "rejected")
    assert "已被占用" in rejected
    state = service.get_state()
    seated = [p for p in state["parties"] if p["status"] == "seated" and p["id"] in {first, second}]
    assert len(seated) == 1
    assert len([t for t in state["tables"] if t["party_id"] in {first, second}]) == 1
