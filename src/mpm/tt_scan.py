r"""Team totals: is Novig's price beatable against the other books?

  python -m mpm.tt_scan report --league NBA --since 2026-10-01 --out C:\MaverickPicks\reports
  python -m mpm.tt_scan scan --league NBA            # latest snapshot: Novig team totals 3%+ better than fair (not alerted unless TT_ALERT=1)

Uses only what the live jobs already stored in core.odds (market 'team_totals', every pregame / close pull since the
jobs started) and the final scores in core.games, so it costs no API credits.

Fair price for a team total = that book's two-sided no-vig Over probability at the same line. The benchmark is Pinnacle
when it posts the line, otherwise the median of the other US books that post it ("consensus", needs 2+ books). Novig
is never part of its own benchmark.

Novig's own team totals: the Odds API does not return them, so they come from the Tracking sheet (the Novig line and
prices logged on the card each night), loaded by mpm.load_workbook as snapshot purpose 'novig_card'.

Edge = fair probability of the side - Novig's price for that side (Novig % as shown in the app). A positive edge means
Novig sells the side cheaper than the market thinks it is worth.

Report:
  1. Coverage: which books post team totals and how often; Novig's two-sided overround vs theirs.
  2. Graded test: for every game-team-side, the last pregame snapshot before tip; Novig edge buckets 0/2/3/5%+ graded at
     Novig's price on the final score. Split by benchmark (Pinnacle vs consensus), Over/Under, and by month.
  3. CLV: Novig price at bet time vs the benchmark's fair price in the closing pull (when there is one).
"""
from __future__ import annotations

import argparse
import collections
import datetime as dt
import math
import os
import statistics
import sys

SHARP = "pinnacle"
EXCHANGE = "novig"
TARGET = "novig"          # the book we would bet; --book draftkings / fanduel / ... / best (best US price per side)
US = ("draftkings", "fanduel", "betmgm", "williamhill_us", "espnbet", "betrivers", "fanatics", "hardrockbet")


def _imp(a: int) -> float:
    return -a / (-a + 100) if a < 0 else 100 / (a + 100)


def _dec(a: int) -> float:
    return 100 / -a if a < 0 else a / 100


def _rows(db, league, since=None, until=None, snapshot_id=None):
    """team_totals rows joined to their snapshot and game."""
    q = ("SELECT o.snapshot_id, s.pulled_at_utc, s.purpose, o.game_id, g.game_date, g.start_utc, g.away_code, g.home_code, "
         "g.away_score, g.home_score, o.bookmaker, o.side, o.team_code, o.point, o.price_american "
         "FROM core.odds o JOIN core.odds_snapshots s ON s.snapshot_id=o.snapshot_id JOIN core.games g ON g.game_id=o.game_id "
         "WHERE o.market='team_totals' AND g.league=?")
    p = [league]
    if snapshot_id is not None:
        q += " AND o.snapshot_id=?"; p.append(snapshot_id)
    if since:
        q += " AND g.game_date>=?"; p.append(since)
    if until:
        q += " AND g.game_date<=?"; p.append(until)
    return db.q(q, tuple(p))


def _ts(x):
    if x is None:
        return None
    if isinstance(x, dt.datetime):
        return x.replace(tzinfo=None)
    return dt.datetime.fromisoformat(str(x)[:19])


def build(rows):
    """-> {snapshot: {(game, team, point): {book: (over_price, under_price)}}} plus game info."""
    snaps = collections.defaultdict(lambda: collections.defaultdict(dict))
    info, meta = {}, {}
    for sid, pulled, purpose, gid, gdate, start, aw, hm, asc, hsc, book, side, team, point, price in rows:
        if team is None or point is None:
            continue
        info[gid] = (str(gdate)[:10], _ts(start), aw, hm, asc, hsc)
        meta[sid] = (_ts(pulled), purpose)
        k = (gid, team, float(point))
        cur = snaps[sid][k].get(book, [None, None])
        cur[0 if side == "over" else 1] = int(price)
        snaps[sid][k][book] = cur
    return snaps, info, meta


def fair(books: dict):
    """Benchmark no-vig Over probability from the non-Novig books at one line: (prob, source, n_books)."""
    def nv(o, u):
        a, b = _imp(o), _imp(u)
        return a / (a + b)
    if SHARP in books and None not in books[SHARP]:
        return nv(*books[SHARP]), "pinnacle", 1
    others = [nv(*v) for b, v in books.items() if b not in (EXCHANGE, SHARP, TARGET) and None not in v and TARGET != 'best']
    if len(others) >= 2:
        return statistics.median(others), "consensus", len(others)
    return None, None, 0


def edges(snaps, info, meta, pregame_only=True):
    """One row per Novig quote x side where a benchmark posts the same line.

    Novig quotes come from API snapshots (when Novig returns team totals there) or from the nightly card logged in the
    Tracking sheet (snapshot purpose 'novig_card', loaded by mpm.load_workbook). The benchmark is the same snapshot when it
    has one, otherwise the latest pre-tip API snapshot of that game at the same line."""
    bench = collections.defaultdict(list)          # (gid, team, point) -> [(pulled, fair, src, n)]
    for sid, lines in snaps.items():
        pulled, purpose = meta[sid]
        for k, books in lines.items():
            f, src, nb = fair(books)
            if f is not None:
                bench[k].append((pulled, f, src, nb, purpose))
    out = []
    for sid, lines in snaps.items():
        pulled, purpose = meta[sid]
        for (gid, team, point), books in lines.items():
            gdate, start, aw, hm, asc, hsc = info[gid]
            if pregame_only and start and pulled and pulled >= start and purpose != "novig_card":
                continue
            nvg = _target_prices(books)
            if not nvg:
                continue
            f, src, nb = fair(books)
            if f is None:
                cands = [b for b in bench.get((gid, team, point), []) if b[4] not in ("close", "novig_card")
                         and (not start or not b[0] or b[0] < start)]
                if not cands:
                    continue
                _, f, src, nb, _ = max(cands, key=lambda b: b[0] or dt.datetime.min)
            pts = asc if team == aw else hsc if team == hm else None
            for i, side in enumerate(("over", "under")):
                if nvg[i] is None:
                    continue
                pf = f if side == "over" else 1 - f
                out.append(dict(sid=sid, pulled=pulled, purpose=purpose, gid=gid, date=gdate, start=start, team=team,
                                point=point, side=side, price=nvg[i], p_novig=_imp(nvg[i]), p_fair=pf,
                                edge=pf - _imp(nvg[i]), src=src, nbooks=nb, pts=pts,
                                novig_two_sided=None if None in nvg else _imp(nvg[0]) + _imp(nvg[1])))
    return out


def _target_prices(books):
    """[over, under] American prices of the book we would bet; 'best' = the best US price for each side."""
    if TARGET != "best":
        return books.get(TARGET)
    best = [None, None]
    for b in US:
        v = books.get(b)
        if not v:
            continue
        for i in (0, 1):
            if v[i] is not None and (best[i] is None or _imp(v[i]) < _imp(best[i])):
                best[i] = v[i]
    return best if any(x is not None for x in best) else None


def misses(snaps, info, meta):
    """Novig card quotes with no benchmark at the same line, and the nearest line the books had."""
    have = collections.defaultdict(set)
    for sid, lines in snaps.items():
        for (gid, team, point), books in lines.items():
            if any(b not in (EXCHANGE, TARGET) for b in books):
                have[(gid, team)].add(point)
    n = tot = 0; gaps = []
    for sid, lines in snaps.items():
        if meta[sid][1] != "novig_card":
            continue
        for (gid, team, point), books in lines.items():
            if (gid, team) not in have:
                continue
            tot += 1
            if point not in have[(gid, team)]:
                n += 1; gaps.append(min(abs(point - p) for p in have[(gid, team)]))
    return n, tot, gaps


def grade(e):
    if e["pts"] is None:
        return None
    m = (e["pts"] - e["point"]) * (1 if e["side"] == "over" else -1)
    return "W" if m > 0 else "L" if m < 0 else "P"


def _stat(rows):
    g = [(grade(r), r["price"]) for r in rows]
    g = [x for x in g if x[0]]
    if not g:
        return None
    pr = [_dec(p) if r == "W" else -1.0 if r == "L" else 0.0 for r, p in g]
    n = len(pr); mu = sum(pr) / n
    sd = math.sqrt(sum((x - mu) ** 2 for x in pr) / max(1, n - 1)) or 1
    return dict(n=n, w=sum(r == "W" for r, _ in g), l=sum(r == "L" for r, _ in g), roi=mu, z=mu / (sd / math.sqrt(n)),
                avg_edge=statistics.mean(r["edge"] for r in rows))


def _fmt(s):
    if not s:
        return "0 | – | – | – | –"
    return f"{s['n']} | {s['w']}-{s['l']} | {100 * s['avg_edge']:+.1f}% | {100 * s['roi']:+.1f}% | {s['z']:+.2f}"


def last_pregame(rows):
    """The bet-time row: for each game-team-side, the last pregame snapshot that had a comparison (any line)."""
    best = {}
    for r in rows:
        k = (r["gid"], r["team"], r["side"])
        if k not in best or r["pulled"] > best[k]["pulled"]:
            best[k] = r
    return list(best.values())


def report(db, league="NBA", since=None, until=None, out_dir=None):
    raw = _rows(db, league, since, until)
    snaps, info, meta = build(raw)
    L = [f"# Team totals: {TARGET} vs the other books ({league}" + (f", from {since}" if since else "") + ")", ""]
    if not raw:
        L.append("No team_totals rows in core.odds for this league / period.")
        return _write(L, out_dir, league)
    # 1. coverage
    games = {r[3] for r in raw}
    per_book = collections.defaultdict(set); two_sided = collections.defaultdict(list)
    for sid, lines in snaps.items():
        for (gid, team, point), books in lines.items():
            for b, (o, u) in books.items():
                per_book[b].add(gid)
                if o is not None and u is not None:
                    two_sided[b].append(_imp(o) + _imp(u))
    L += ["## 1. Who posts team totals", "",
          f"{len(games)} games, {len(snaps)} snapshots with team totals, {sum(len(v) for v in snaps.values()):,} game-team-line quotes.", "",
          "| Book | Games with a team total | Share of games | Two-sided overround (median) |", "|---|---|---|---|"]
    for b in sorted(per_book, key=lambda b: -len(per_book[b])):
        ov = statistics.median(two_sided[b]) if two_sided[b] else None
        L.append(f"| {b} | {len(per_book[b])} | {100 * len(per_book[b]) / len(games):.0f}% | "
                 + (f"{100 * ov:.1f}%" if ov else "–") + " |")
    # 2. graded test
    E = edges(snaps, info, meta)
    pre = [r for r in E if r["purpose"] != "close"] or E
    src_n = collections.Counter("Tracking card (6 PM-ish)" if r["purpose"] == "novig_card" else "API pull" for r in pre)
    mn, mt, gaps = misses(snaps, info, meta)
    bet = [r for r in last_pregame(pre) if grade(r)]
    L += ["", "## 2. Graded at the bet book's price (last pregame snapshot per team total and side)", "",
          f"{len(pre):,} comparable {TARGET} quotes ({', '.join(f'{v:,} from {k}' for k, v in src_n.items()) or 'none'}); "
          f"{len(bet)} game-team-sides with a final score."
          + (f" {mn} of {mt} Novig card lines had no book at the same number (median gap {statistics.median(gaps):g} pts)." if mt and gaps else ""), "",
          "| Edge vs fair (bet book) | Bets | W-L | Avg edge | ROI | z |", "|---|---|---|---|---|---|"]
    for lo, hi, lab in ((-1, -0.03, "below −3% (Novig dearer)"), (-0.03, 0, "−3% to 0"), (0, 0.02, "0 to 2%"),
                        (0.02, 0.03, "2 to 3%"), (0.03, 0.05, "3 to 5%"), (0.05, 1, "5%+")):
        L.append(f"| {lab} | " + _fmt(_stat([r for r in bet if lo <= r["edge"] < hi])) + " |")
    for thr in (0.02, 0.03, 0.05):
        L.append(f"| **{int(thr * 100)}%+ (cumulative)** | " + _fmt(_stat([r for r in bet if r["edge"] >= thr])) + " |")
    L += ["", "| 3%+ edge, split | Bets | W-L | Avg edge | ROI | z |", "|---|---|---|---|---|---|"]
    hot = [r for r in bet if r["edge"] >= 0.03]
    for lab, f in (("benchmark Pinnacle", lambda r: r["src"] == "pinnacle"), ("benchmark consensus", lambda r: r["src"] == "consensus"),
                   ("Over", lambda r: r["side"] == "over"), ("Under", lambda r: r["side"] == "under"),
                   ("3+ books in consensus", lambda r: r["nbooks"] >= 3)):
        L.append(f"| {lab} | " + _fmt(_stat([r for r in hot if f(r)])) + " |")
    months = sorted({r["date"][:7] for r in bet})
    if months:
        L += ["", "| Month | All team totals at the bet book | 3%+ edge |", "|---|---|---|"]
        for m in months:
            a = _stat([r for r in bet if r["date"][:7] == m]); h = _stat([r for r in hot if r["date"][:7] == m])
            L.append(f"| {m} | " + (f"{a['w']}-{a['l']} {100 * a['roi']:+.1f}%" if a else "–") + " | "
                     + (f"{h['w']}-{h['l']} {100 * h['roi']:+.1f}%" if h else "–") + " |")
    # 3. CLV against the closing benchmark
    close_sids = [s for s, (t, p) in meta.items() if p == "close"]
    if close_sids:
        closing = {}
        for sid in close_sids:
            for (gid, team, point), books in snaps[sid].items():
                f, src, nb = fair(books)
                if f is not None:
                    k = (gid, team, point)
                    if k not in closing or meta[sid][0] > closing[k][1]:
                        closing[k] = (f, meta[sid][0])
        clv = []
        for r in hot:
            c = closing.get((r["gid"], r["team"], r["point"]))
            if c:
                pc = c[0] if r["side"] == "over" else 1 - c[0]
                clv.append(pc - r["p_novig"])
        L += ["", "## 3. Closing line value of the 3%+ edges", ""]
        L.append(f"{len(clv)} of {len(hot)} have a closing benchmark at the same line: average CLV "
                 f"{100 * statistics.mean(clv):+.2f}% ({sum(1 for x in clv if x > 0)} beat the close)." if clv else
                 "No closing benchmark at the same line yet.")
    L += ["", "Reading it: a real edge shows up as positive ROI that grows with the edge bucket, holds on both Over and "
          "Under, and beats the closing price. Fewer than ~150 graded 3%+ bets is not enough to tell luck from edge."]
    return _write(L, out_dir, league)


def _write(L, out_dir, league):
    text = "\n".join(L)
    if out_dir:
        os.makedirs(out_dir, exist_ok=True)
        fp = os.path.join(out_dir, f"tt_scan_{league}_{TARGET}_{dt.date.today():%Y%m%d}.md")
        open(fp, "w", encoding="utf-8").write(text)
        print(f"report written to {fp}")
    return text


def scan(db, league="NBA", snapshot_id=None, min_edge=0.03, now=None):
    """Novig team totals priced min_edge+ below the benchmark's fair price in one snapshot (default: the latest)."""
    if snapshot_id is None:
        r = db.one("SELECT MAX(snapshot_id) FROM core.odds_snapshots WHERE league=? AND purpose<>'novig_card'", (league,))
        snapshot_id = r[0] if r else None
    if snapshot_id is None:
        return []
    snaps, info, meta = build(_rows(db, league, snapshot_id=snapshot_id))
    now = now or dt.datetime.utcnow()
    out = []
    for r in edges(snaps, info, meta, pregame_only=False):
        if r["start"] and r["start"] <= now:
            continue
        if r["edge"] >= min_edge:
            out.append(f"{r['team']} TT {r['side'].title()} {r['point']:g} at Novig {100 * r['p_novig']:.1f}% "
                       f"(fair {100 * r['p_fair']:.1f}% from {r['src'] if r['src'] == 'pinnacle' else str(r['nbooks']) + '-book consensus'}; "
                       f"edge {100 * r['edge']:+.1f}%)")
    return sorted(out)


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=["report", "scan"])
    ap.add_argument("--league", default="NBA")
    ap.add_argument("--since"); ap.add_argument("--until")
    ap.add_argument("--min-edge", type=float, default=0.03)
    ap.add_argument("--book", default="novig", help="book to bet: novig (from the Tracking card), draftkings, fanduel, ..., or best")
    ap.add_argument("--out", default=r"C:\MaverickPicks\reports")
    a = ap.parse_args(argv)
    global TARGET
    TARGET = a.book
    from .db import session
    with session() as db:
        if a.cmd == "report":
            print(report(db, a.league, a.since, a.until, a.out))
        else:
            got = scan(db, a.league, min_edge=a.min_edge)
            print("\n".join(got) if got else "no Novig team total is priced below fair by the threshold")
            if got and db.config("TT_ALERT", "0") == "1":
                from .watch import toast
                for line in got[:8]:
                    toast("MaverickPicks: team-total value on Novig", line)


if __name__ == "__main__":
    sys.exit(main())
