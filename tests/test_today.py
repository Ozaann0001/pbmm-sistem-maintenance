from datetime import UTC, date, datetime

from pbmm.core import db


def test_today_follows_the_site_not_the_server(monkeypatch):
    early = datetime(2027, 1, 4, 23, 30, tzinfo=UTC)  # jam 07.30 WITA tanggal 5
    assert db.today(early) == date(2027, 1, 5)
    monkeypatch.setenv("PBMM_UTC_OFFSET", "0")
    assert db.today(early) == date(2027, 1, 4)
