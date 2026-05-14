import dry_age


def test_main_returns_zero() -> None:
    assert dry_age.main([]) == 0
