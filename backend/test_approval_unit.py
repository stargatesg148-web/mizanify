import os
os.environ.setdefault("DATABASE_URL", "sqlite:///./test_unit.db")

def test_placeholder():
    assert True
