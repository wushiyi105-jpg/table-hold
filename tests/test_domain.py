import pytest

from table_hold.domain.board import (
    BoardError,
    available_options,
    clear_table,
    free_tables,
    next_party,
    occupied_tables,
    register,
    seat,
    seed_state,
    skip,
    waiting,
)


def test_seed_has_floor_queue_and_child_constraint():
    state = seed_state()
    assert len(state["tables"]) == 6
    assert len(free_tables(state)) == 4
    assert len(occupied_tables(state)) == 2
    assert len(waiting(state)) == 4
    assert next_party(state)["id"] == "P1"
    assert available_options(state, next(p for p in state["parties"] if p["id"] == "P2")) == []
    assert any(table["chair"] for table in free_tables(state)) is False


def test_seat_next_party_and_reject_same_table_twice():
    state = seed_state()
    state, message = seat(state, "P1", "T1")
    assert "T1" in message
    assert next(p for p in state["parties"] if p["id"] == "P1")["status"] == "seated"
    assert next(t for t in state["tables"] if t["id"] == "T1")["party_id"] == "P1"
    with pytest.raises(BoardError, match="已被占用"):
        seat(state, "P4", "T1")


def test_clear_child_table_makes_that_party_seatable():
    state = seed_state()
    state, _ = clear_table(state, "T3")
    child_party = next(p for p in state["parties"] if p["id"] == "P2")
    options = available_options(state, child_party)
    assert [option["table_ids"] for option in options] == [["T3"]]
    state, message = seat(state, "P2", "T3")
    assert "已入座" in message


def test_skip_and_register_keep_queue_order():
    state = seed_state()
    state, _ = skip(state, "P1")
    assert next_party(state)["id"] == "P2"
    state, party_id = register(state, "新客人", "3", "靠窗", False, "18:40")
    assert party_id.startswith("P")
    assert next(p for p in state["parties"] if p["id"] == party_id)["status"] == "waiting"
    with pytest.raises(BoardError, match="已有"):
        register(state, "新客人", "2", "", False)


def test_invalid_people_and_bad_combo_are_explained():
    state = seed_state()
    with pytest.raises(BoardError, match="1–12"):
        register(state, "超大队", "13", "", False)
    with pytest.raises(BoardError, match="合桌关系"):
        seat(state, "P4", "T4+T5")
