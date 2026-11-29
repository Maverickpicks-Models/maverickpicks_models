"""Team-total scan: Novig vs Pinnacle / consensus fair price, graded on final scores."""
import datetime as dt
from sqlite_db import make_db
from mpm import tt_scan
from mpm.oddsapi import implied


def _snap(db, purpose, pulled, rows):
    sid = db.insert_id("core.odds_snapshots", {"league": "NBA", "purpose": purpose, "source": "t", "pulled_at_utc": pulled}, "snapshot_id")
    db.many("INSERT INTO core.odds (snapshot_id, game_id, bookmaker, market, side, team_code, point, price_american, implied_prob) "
            "VALUES (?,?,?,?,?,?,?,?,?)", [(sid, g, b, "team_totals", s, t, p, pr, round(implied(pr), 5)) for g, b, s, t, p, pr in rows])
    return sid


def _db():
    db = make_db()
    for gid, a, h, asc, hsc in ((1, "HOU", "IND", 120, 100), (2, "BOS", "NYK", 100, 110)):
        db.x("INSERT INTO core.games (game_id, league, game_date, start_utc, away_code, home_code, away_score, home_score, status) "
             "VALUES (?,?,?,?,?,?,?,?,'final')", (gid, "NBA", "2026-11-18", "2026-11-19 00:00:00", a, h, asc, hsc))
    pre = [
        # game 1 HOU 115.5: Pinnacle fair Over ~57%, Novig sells the Over at 50% -> +7% edge, Over wins (120)
        (1, "novig", "over", "HOU", 115.5, 100), (1, "novig", "under", "HOU", 115.5, -110),
        (1, "pinnacle", "over", "HOU", 115.5, -140), (1, "pinnacle", "under", "HOU", 115.5, 115),
        # game 2 NYK 112.5: no Pinnacle, consensus of 3 books says ~50%; Novig Under at 45% -> +5%, Under wins (110)
        (2, "novig", "over", "NYK", 112.5, -125), (2, "novig", "under", "NYK", 112.5, 122),
        (2, "draftkings", "over", "NYK", 112.5, -110), (2, "draftkings", "under", "NYK", 112.5, -110),
        (2, "fanduel", "over", "NYK", 112.5, -112), (2, "fanduel", "under", "NYK", 112.5, -108),
        (2, "betmgm", "over", "NYK", 112.5, -108), (2, "betmgm", "under", "NYK", 112.5, -112),
    ]
    _snap(db, "pregame", "2026-11-18 23:00:00", pre)
    _snap(db, "close", "2026-11-18 23:55:00", [(1, "pinnacle", "over", "HOU", 115.5, -150), (1, "pinnacle", "under", "HOU", 115.5, 125)])
    return db


def test_report_grades_edges(tmp_path):
    text = tt_scan.report(_db(), "NBA", out_dir=str(tmp_path))
    print(text)
    assert "| pinnacle |" in text and "| novig |" in text
    assert "| **3%+ (cumulative)** | 2 | 2-0 |" in text, text
    assert "average CLV" in text


def test_scan_flags_value_before_tip():
    db = _db()
    sid = db.one("SELECT MIN(snapshot_id) FROM core.odds_snapshots")[0]
    got = tt_scan.scan(db, "NBA", snapshot_id=sid, now=dt.datetime(2026, 11, 18, 23, 30))
    assert any(g.startswith("HOU TT Over 115.5") and "pinnacle" in g for g in got), got
    assert any(g.startswith("NYK TT Under 112.5") and "3-book consensus" in g for g in got), got
    assert not any("HOU TT Under" in g for g in got)
    assert tt_scan.scan(db, "NBA", snapshot_id=sid, now=dt.datetime(2026, 11, 19, 0, 30)) == []


def test_novig_from_tracking_card_vs_api_books(tmp_path):
    """Odds API has no Novig team totals: Novig comes from the card ('novig_card'), books from the pregame pull."""
    db = make_db()
    db.x("INSERT INTO core.games (game_id, league, game_date, start_utc, away_code, home_code, away_score, home_score, status) "
         "VALUES (1,'NBA','2026-11-25','2026-11-26 00:30:00','CLE','NYK',102,121,'final')")
    _snap(db, "pregame", "2026-11-25 22:00:00", [
        (1, "pinnacle", "over", "NYK", 113.5, -130), (1, "pinnacle", "under", "NYK", 113.5, 108),
        (1, "draftkings", "over", "NYK", 113.5, -125), (1, "draftkings", "under", "NYK", 113.5, 102)])
    _snap(db, "novig_card", "2026-11-25 23:00:00", [
        (1, "novig", "over", "NYK", 113.5, 100), (1, "novig", "under", "NYK", 113.5, -120),
        (1, "novig", "over", "CLE", 108.5, -110), (1, "novig", "under", "CLE", 108.5, -110)])
    text = tt_scan.report(db, "NBA", out_dir=str(tmp_path))
    print(text)
    assert "from Tracking card" in text
    assert "| **3%+ (cumulative)** | 1 | 1-0 |" in text, text          # NYK Over 113.5 at 50% vs Pinnacle ~55%, 121 scored
    assert "1 of 2 Novig card lines had no book at the same number" in text or "had no book" not in text


def test_other_book_and_best_price(tmp_path):
    db = _db()
    try:
        tt_scan.TARGET = "draftkings"
        text = tt_scan.report(db, "NBA", out_dir=str(tmp_path))
        assert text.startswith("# Team totals: draftkings")
        assert "| −3% to 0 | 2 | 1-1 |" in text, text          # DK -110 both ways vs ~50% fair: about -2.4% each side
        tt_scan.TARGET = "best"
        text = tt_scan.report(db, "NBA", out_dir=str(tmp_path))
        assert "0 comparable" in text, text                    # best price is judged against Pinnacle only (absent here)
    finally:
        tt_scan.TARGET = "novig"
