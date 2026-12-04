from backend.rules import ELEVATED, FAILURE, FIRE, MODERATE, OK, Reading, Thresholds, node_level

T = Thresholds(elevated_temp_c=45, fire_temp_c=55, flame_confirm_s=150, fire_hold_s=600, offline_after_s=180)


def r(at, smoke=False, flame=False, temp=21.0, errors=0):
    return Reading(at, smoke, flame, temp, errors)


def level(readings, now=1000):
    return node_level(readings, now, T)[0]


def test_levels_from_one_report():
    assert level([r(990)]) == OK
    assert level([r(990, temp=50)]) == MODERATE
    assert level([r(990, smoke=True)]) == ELEVATED
    assert level([r(990, flame=True)]) == ELEVATED
    assert level([r(990, smoke=True, flame=True)]) == FIRE
    assert level([r(990, smoke=True, temp=60)]) == FIRE
    assert level([r(990, temp=None, errors=1)]) == FAILURE


def test_flame_twice_is_fire_only_within_window():
    assert level([r(900, flame=True), r(990, flame=True)]) == FIRE
    assert level([r(700, flame=True), r(990, flame=True)]) == ELEVATED


def test_silence_means_failure():
    assert level([r(500)]) == FAILURE
    assert level([]) == FAILURE


def test_fire_holds_after_node_goes_silent():
    fire = [r(0, smoke=True, flame=True)]
    assert level(fire, now=500) == FIRE              # cisza, ale minęło mniej niż 600 s
    assert level(fire, now=700) == FAILURE           # po 600 s: awaria
    assert level([*fire, r(100)], now=200) == FIRE   # spokojny raport nie gasi pożaru od razu
