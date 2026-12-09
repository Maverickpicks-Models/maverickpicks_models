

def test_dec1_stakes():
    from mpm import nhl_rules as R
    assert R.stake(["E"], "Over") == 0.0
    assert R.stake(["GU"], "Under") == 0.0          # Dec 9: track only
    assert R.stake(["D", "OD"], "Over") == 5.0      # Dec 9: D track only, OD $5
    assert R.SIDE_CAP == 25


def test_dec9_tired_over_and_both_sides():
    from mpm.nhl_rules import Slate, Game, evaluate, NIGHT_SIDE_CAP
    from tests.test_nhl_model import toy_model
    assert NIGHT_SIDE_CAP == 75
    m = toy_model()
    g = Game("NYI", "SJS", "Ilya Sorokin", "Yaroslav Askarov", -150, 130, 6.5, 105, -125,
             [(2.5, -150, 125), (3.5, 140, -170)], [(2.5, 120, -145), (3.5, 230, -300)])
    for b2b in (set(), {"NYI"}, {"SJS"}):
        r = evaluate(Slate(m, b2b=b2b), g)
        for pl in r.plays:
            team = "NYI" if pl.market == "TT Away" else ("SJS" if pl.market == "TT Home" else None)
            if pl.market.startswith("TT") and pl.side == "Over" and team in b2b:
                assert pl.stake == 0
        dirs = {}
        for pl in r.plays:
            if pl.market.startswith("TT"):
                dirs.setdefault(pl.market, set()).add(pl.side)
        assert all(len(v) == 1 for v in dirs.values())
