from pathlib import Path


def test_no_test_calls_asyncio_run():
    # asyncio.run() closes the global event loop that Google's services use later in the same run; use a private loop
    # (asyncio.new_event_loop(), as tests/test_api.py does) instead. tests/smoke/ holds standalone scripts, not tests.
    here = Path(__file__)
    offenders = [p.name for p in here.parent.glob("test_*.py") if p != here and "asyncio.run(" in p.read_text(encoding="utf-8")]
    assert offenders == []
