#!/usr/bin/env python3
"""FPL coach xP: the port of Bottinho's projection (fplextras.js projectPoints + blendXp + parseOnside).
Offline, nothing posted.   python3 tests/test_fpl_xp.py"""
import os
import sys
from pathlib import Path

os.environ.setdefault("DRY_RUN", "1")
os.environ.setdefault("KEEPALIVE", "0")
os.environ.setdefault("R21_SIGN", "no")
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import bot  # noqa: E402

# Bottinho's test striker (a 2026 Haaland: 6.5 a game, 0.74 xG/90, a quiet month so ep_next/form is only 2.0)
STRIKER = {"id": 1, "team": 1, "element_type": 4, "points_per_game": "6.5", "minutes": 979, "starts": 11, "bonus": 14,
           "expected_goals_per_90": "0.74", "expected_assists_per_90": "0.08", "clean_sheets_per_90": "0.3",
           "expected_goals_conceded_per_90": "1", "saves_per_90": "0", "chance_of_playing_next_round": None,
           "status": "a", "ep_next": "2.0", "form": "2.0"}


def test_projection_matches_bottinho():
    home = bot._fpl_project(STRIKER, [(True, 2)], 11)
    away = bot._fpl_project(STRIKER, [(False, 5)], 11)
    assert home == 7.2, home                      # worked by hand from projectPoints: 3.718 + 0.5 * 7.0374 = 7.24
    assert 6 < home < 9 and 4 < away < home, (home, away)
    assert bot._fpl_project(STRIKER, [], 11) == 0, "blank gameweek"
    assert bot._fpl_project({**STRIKER, "chance_of_playing_next_round": 0, "status": "i"}, [(True, 2)], 11) == 0, "injured"
    assert bot._fpl_project({**STRIKER, "chance_of_playing_next_round": 50, "status": "d"}, [(True, 2)], 11) < home * 0.6
    assert bot._fpl_project(STRIKER, [(True, 2), (False, 3)], 11) > home * 1.6, "double gameweek counts both games"


def test_onside_parse_and_blend():
    csv = ("gw,deadline_utc,captured_at,model_version,player_id,player_name,onside_xp,fpl_ep_next\n"
           "11,x,x,v5,7,A,9.9,1\n12,x,x,v5,7,A,4.4,1\n12,x,x,v5,8,B,,1\n")
    m = bot._onside_parse(csv, 12)
    assert m.get(7) == 4.4 and 8 not in m, m
    assert bot._blend_xp(6.4, 4.4) == 5.4
    assert bot._blend_xp(6.4, None) == 6.4
    assert bot._blend_xp(0, 4.4) == 0
    assert bot._onside_parse("<html>down</html>", 12) == {}


def test_form_spike_cannot_beat_better_projection():
    """A squad player on a hot month (FPL ep_next/form 9.0) vs a proven starter in a quiet month (ep_next 2.0),
    same fixture: the starter must project higher. Under the old ep_next model the spike won 9.0 to 2.0."""
    spike = {**STRIKER, "id": 2, "element_type": 3, "points_per_game": "3.1", "minutes": 520, "starts": 5, "bonus": 3,
             "expected_goals_per_90": "0.12", "expected_assists_per_90": "0.10", "ep_next": "9.0", "form": "9.0"}
    star = {**STRIKER, "id": 3, "element_type": 3, "ep_next": "2.0", "form": "2.0"}
    boot = {"events": [{"id": i, "finished": i <= 11} for i in range(1, 15)], "elements": [spike, star]}
    fixtures = [{"event": 12, "team_h": 1, "team_a": 2, "team_h_difficulty": 3, "team_a_difficulty": 3},
                {"event": 13, "team_h": 2, "team_a": 1, "team_h_difficulty": 3, "team_a_difficulty": 3},
                {"event": 14, "team_h": 1, "team_a": 3, "team_h_difficulty": 3, "team_a_difficulty": 3}]
    xp, _ = bot._fpl_xp(boot, fixtures, 12, onside_text="")
    assert xp[3][0] > xp[2][0], (xp[3], xp[2])
    assert sum(xp[3]) > sum(xp[2]), (xp[3], xp[2])
    # even if Onside rated the spike's week sky-high, the blend can't hand him the edge over a clearly better projection
    ons = "gw,player_id,onside_xp\n12,2,6.0\n12,3,5.0\n"
    xp2, _ = bot._fpl_xp(boot, fixtures, 12, onside_text=ons)
    assert xp2[3][0] > xp2[2][0], (xp2[3], xp2[2])
    # and ep_next / form are not read at all
    boot["elements"][0] = {**spike, "ep_next": "99", "form": "99"}
    assert bot._fpl_xp(boot, fixtures, 12, onside_text="")[0][2] == xp[2]


def test_race_card_live_projection_uses_model_not_ep_this():
    """fpl_data's 'still to come' figure (main FPL race card) comes from _fpl_xp, never FPL's ep_this/ep_next/form."""
    spike = {**STRIKER, "id": 2, "web_name": "Spike", "element_type": 3, "points_per_game": "3.1", "minutes": 520, "starts": 5,
             "bonus": 3, "expected_goals_per_90": "0.12", "expected_assists_per_90": "0.10", "ep_this": "9.0", "ep_next": "9.0", "form": "9.0"}
    star = {**STRIKER, "id": 3, "web_name": "Star", "element_type": 3, "ep_this": "2.0", "ep_next": "2.0", "form": "2.0"}
    events = [{"id": i, "finished": i <= 11, "is_current": i == 12, "is_next": i == 13, "deadline_time": "2026-12-20T11:00:00Z"}
              for i in range(1, 39)]
    fx = [{"event": 12, "team_h": 1, "team_a": 2, "team_h_difficulty": 3, "team_a_difficulty": 3, "started": False,
           "finished": False, "minutes": 0}]
    picks = {"picks": [{"element": 2, "position": 1, "is_captain": False, "is_vice_captain": False, "multiplier": 1},
                       {"element": 3, "position": 2, "is_captain": False, "is_vice_captain": False, "multiplier": 1}],
             "entry_history": {"points": 0, "event_transfers_cost": 0}, "active_chip": None}
    api = {"bootstrap-static/": {"elements": [spike, star], "events": events, "chips": []},
           f"leagues-classic/{bot.FPL_LEAGUE}/standings/": {"league": {"name": "L"}, "standings": {"results": [
               {"entry": 9, "player_name": "Rick", "entry_name": "R"}]}},
           "fixtures/?event=12": fx, "event/12/live/": {"elements": []},
           "entry/9/history/": {"current": [], "chips": []}, "entry/9/event/12/picks/": picks}
    real_fpl, real_ons = bot._fpl, bot._onside_text
    bot._fpl, bot._onside_text = (lambda path: api[path]), (lambda: "")
    try:
        d = bot.fpl_data()
        xp, _ = bot._fpl_xp(api["bootstrap-static/"], fx, 12, n=1, onside_text="")
    finally:
        bot._fpl, bot._onside_text = real_fpl, real_ons
    m = d["mgrs"][0]
    want = xp[2][0] + xp[3][0]
    assert abs(m["proj_gw"] - want) < 1e-6, (m["proj_gw"], want)
    assert abs(m["proj_gw"] - 11.0) > 0.5, "still reading ep_this (9.0 + 2.0)"


if __name__ == "__main__":
    for name, fn in list(globals().items()):
        if name.startswith("test_"):
            fn()
            print("PASS", name)
