from app.data.emergency_services import get_services, EMERGENCY_SERVICES


def test_lebanon_no_verified_records():
    assert get_services("LB") is None


def test_uae_no_verified_records():
    assert get_services("AE") is None


def test_saudi_no_verified_records():
    assert get_services("SA") is None


def test_unknown_country_returns_none():
    assert get_services("ZZ") is None


def test_expired_not_returned():
    svcs = get_services("XX")
    assert svcs is None