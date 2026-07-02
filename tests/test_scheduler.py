"""Unit tests for the scheduler. Pure function, no database, no network."""
import pytest

from app.scheduler import MIN_EASE, schedule


def test_good_progression_grows():
    ease, interval = 2.5, 0
    seen = []
    for _ in range(4):
        ease, interval = schedule(ease, interval, 2)
        seen.append(interval)
    assert seen[0] == 1
    assert seen[1] == 3
    assert seen == sorted(seen)
    assert seen[-1] > seen[1]


def test_fail_resets_interval_and_drops_ease():
    ease, interval = schedule(2.5, 21, 0)
    assert interval == 1
    assert ease < 2.5


def test_ease_never_falls_below_floor():
    ease, interval = 2.5, 5
    for _ in range(30):
        ease, interval = schedule(ease, interval, 0)
    assert ease == MIN_EASE


def test_easy_outgrows_good():
    _, good = schedule(2.5, 6, 2)
    _, easy = schedule(2.5, 6, 3)
    assert easy > good


def test_hard_keeps_problem_close():
    _, hard = schedule(2.5, 6, 1)
    _, good = schedule(2.5, 6, 2)
    assert hard < good


def test_invalid_grade_rejected():
    with pytest.raises(ValueError):
        schedule(2.5, 1, 4)
