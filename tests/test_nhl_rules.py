

def test_dec1_stakes():
    from mpm import nhl_rules as R
    assert R.stake(["E"], "Over") == 0.0
    assert R.stake(["GU"], "Under") == 7.5
    assert R.stake(["D", "OD"], "Over") == 7.5
    assert R.SIDE_CAP == 25
