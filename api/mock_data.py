"""Hardcoded sample match data so app demos even when RapidAPI quota is depleted."""
from state import Bowler, OverResult


SAMPLE_TEAM_A = "Mumbai Indians"
SAMPLE_TEAM_B = "Chennai Super Kings"
SAMPLE_SERIES = "IPL Sample (offline)"

SAMPLE_BOWLERS = [
    Bowler(id="b_bumrah", name="Jasprit Bumrah", archetype="pace"),
    Bowler(id="b_chahar", name="Deepak Chahar", archetype="pace"),
    Bowler(id="b_jadeja", name="Ravindra Jadeja", archetype="spin"),
    Bowler(id="b_chahal", name="Yuzvendra Chahal", archetype="spin"),
    Bowler(id="b_shami", name="Mohammed Shami", archetype="pace"),
    Bowler(id="b_axar",  name="Axar Patel", archetype="spin"),
]

# 20-over sample: bowler rotation, runs/wickets per over.
SAMPLE_OVERS: list[OverResult] = [
    OverResult(over=1,  bowler_id="b_bumrah", bowler_name="Jasprit Bumrah",     runs=4,  wickets=0),
    OverResult(over=2,  bowler_id="b_chahar", bowler_name="Deepak Chahar",      runs=8,  wickets=1),
    OverResult(over=3,  bowler_id="b_bumrah", bowler_name="Jasprit Bumrah",     runs=2,  wickets=1),
    OverResult(over=4,  bowler_id="b_shami",  bowler_name="Mohammed Shami",     runs=12, wickets=0),
    OverResult(over=5,  bowler_id="b_jadeja", bowler_name="Ravindra Jadeja",    runs=6,  wickets=0),
    OverResult(over=6,  bowler_id="b_chahar", bowler_name="Deepak Chahar",      runs=15, wickets=0),
    OverResult(over=7,  bowler_id="b_chahal", bowler_name="Yuzvendra Chahal",   runs=5,  wickets=1),
    OverResult(over=8,  bowler_id="b_jadeja", bowler_name="Ravindra Jadeja",    runs=4,  wickets=0),
    OverResult(over=9,  bowler_id="b_axar",   bowler_name="Axar Patel",         runs=9,  wickets=0),
    OverResult(over=10, bowler_id="b_chahal", bowler_name="Yuzvendra Chahal",   runs=3,  wickets=1),
    OverResult(over=11, bowler_id="b_jadeja", bowler_name="Ravindra Jadeja",    runs=11, wickets=0),
    OverResult(over=12, bowler_id="b_axar",   bowler_name="Axar Patel",         runs=7,  wickets=0),
    OverResult(over=13, bowler_id="b_shami",  bowler_name="Mohammed Shami",     runs=14, wickets=0),
    OverResult(over=14, bowler_id="b_chahar", bowler_name="Deepak Chahar",      runs=8,  wickets=1),
    OverResult(over=15, bowler_id="b_bumrah", bowler_name="Jasprit Bumrah",     runs=4,  wickets=1),
    OverResult(over=16, bowler_id="b_shami",  bowler_name="Mohammed Shami",     runs=10, wickets=0),
    OverResult(over=17, bowler_id="b_chahal", bowler_name="Yuzvendra Chahal",   runs=13, wickets=0),
    OverResult(over=18, bowler_id="b_bumrah", bowler_name="Jasprit Bumrah",     runs=6,  wickets=2),
    OverResult(over=19, bowler_id="b_shami",  bowler_name="Mohammed Shami",     runs=8,  wickets=0),
    OverResult(over=20, bowler_id="b_bumrah", bowler_name="Jasprit Bumrah",     runs=5,  wickets=1),
]
