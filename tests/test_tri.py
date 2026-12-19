"""Three-valued logic: unknown must never read as fine. Test inputs are synthetic."""
from src.core.tri import Check, Tri, all_of, confirm


def c(state, group="", name="x"): return Check(name, state, "t", group)


def test_empty_is_unknown_not_yes():
    assert all_of([]) is Tri.UNKNOWN


def test_precedence_no_over_unknown_over_yes():
    assert all_of([c(Tri.YES), c(Tri.UNKNOWN)]) is Tri.UNKNOWN
    assert all_of([c(Tri.UNKNOWN), c(Tri.NO)]) is Tri.NO
    assert all_of([c(Tri.YES), c(Tri.YES)]) is Tri.YES


def test_two_signals_same_group_count_once():
    assert confirm([c(Tri.YES, "vol", "a"), c(Tri.YES, "vol", "b")]).state is Tri.UNKNOWN   # D-009: not independent


def test_two_independent_groups_confirm():
    assert confirm([c(Tri.YES, "vol"), c(Tri.YES, "oi")]).state is Tri.YES


def test_any_disagreement_blocks_even_with_two_yes():
    assert confirm([c(Tri.YES, "vol"), c(Tri.YES, "oi"), c(Tri.NO, "price")]).state is Tri.NO


def test_no_signals_is_unknown():
    assert confirm([]).state is Tri.UNKNOWN
