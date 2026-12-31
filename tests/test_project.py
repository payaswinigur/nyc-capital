import sys
from pathlib import Path

import pandas as pd
import pytest

sys.path.insert(0, str(Path(__file__).parent.parent))
from build_db import clean_date, clean_phase, make_budget, make_schedule
from labels import cause, project_type
from model import late_table, number_reports

PERIODS = [202305, 202309, 202401, 202405, 202409, 202501]


def raw_schedule(dates, kind=None, reasons=None):
    n = len(dates)
    return pd.DataFrame({"reporting_period": PERIODS[:n], "managing_agency": "DOT", "pid": 1,
                         "agency_project_name": "Test Bridge", "current_phase": "Construction", "completion_date": dates,
                         "completion_date_type": kind or ["Forecast"] * n,
                         "reason_for_forecast_completion_change": reasons or [None] * n,
                         "data_date": ["2023-05-01"] * n})


def late(dates, **options):
    schedule = make_schedule(raw_schedule(dates, **options))
    project = pd.DataFrame({"period": PERIODS[:len(dates)], "pid": 1, "type": "Bridges", "borough": "Bronx",
                            "description": "", "phase_start": pd.Timestamp("2022-01-01"), "total_budget": 100.0,
                            "spend_to_date": 10.0})
    return late_table(*number_reports(schedule, project))


@pytest.mark.parametrize("text, short, group", [
    ("PROJECT DELAYED DUE TO BUDGETARY CONSTRAINTS", "Budget constraints", "City decisions"),
    ("PROJECT DELAYED DUE TO UNFORESEEN HAZARDOUS CONDITION", "Hazardous conditions found", "Surprises on site"),
    ("PROJECT DELAYED DUE TO UNFORESEEN HAZARDOUS CONDITIONS", "Hazardous conditions found", "Surprises on site"),
    (None, "No reason given", "No reason given")])
def test_causes(text, short, group):
    assert cause(text) == (short, group)


def test_types():
    assert project_type("FAIR BRIDGES") == "Bridges"
    assert project_type("Park Pedestrian Bridges") == "Bridges"
    assert project_type("OFF-STREET PARKING FACILITIES") == "Streets and sidewalks"
    assert project_type("ROUTINE RECONSTRUCTION", "NYPD") == "Police, fire and courts"
    assert project_type(None) == "Public buildings and other"


def test_date_typos_are_dropped():
    assert clean_date(pd.Series(["3026-01-01T00:00:00", "2026-01-01T00:00:00"])).isna().tolist() == [True, False]


def test_phase_spellings_match():
    spellings = pd.Series(["(Design)", "CONSTRUCTION", "Construction procurement"])
    assert clean_phase(spellings).tolist() == ["Design", "Construction", "Procurement"]


def test_days_moved_and_cause():
    df = make_schedule(raw_schedule(["2025-01-01", "2025-01-31", "2025-01-01"],
                                    reasons=[None, "DUE TO BUDGETARY CONSTRAINTS", None]))
    assert df["days_moved"].tolist()[1:] == [30, -30]
    assert df["cause"].tolist()[1] == "Budget constraints"
    assert df["cause"].isna().tolist() == [True, False, True]  # moving earlier needs no reason


def test_budget_is_compared_with_first_record():
    raw = pd.DataFrame({"managing_agency": "DOT", "fms_id": "A", "year_month_reported": [202305, 202309],
                        "total_budget": [100, 150], "spend_to_date": [0, 10]})
    df = make_budget(raw)
    assert df["first_budget"].tolist() == [100, 100] and df["dollars_moved"].tolist()[1] == 50


def test_outcome_looks_one_year_ahead():
    df = late(["2025-01-01", "2025-01-01", "2025-01-01", "2025-06-01", "2025-06-01", "2025-06-01"])
    assert df["outcome"].tolist()[:3] == [1, 1, 1]


def test_no_outcome_until_a_year_has_passed():
    df = late(["2025-01-01"] * 6)
    assert df["outcome"].isna().tolist() == [False, False, False, True, True, True]


def test_finished_project_counts():
    df = late(["2025-01-01", "2025-08-01", None, None, None, None], kind=["Forecast", "Actual"] + ["Forecast"] * 4)
    assert df["outcome"].iloc[0] == 1


def test_model_inputs_never_use_the_future():
    calm = late(["2025-01-01"] * 6)
    changed = late(["2025-01-01"] * 3 + ["2027-01-01"] * 3)
    inputs = ["times_late", "last_move", "total_move", "days_to_finish", "reports_seen", "last_cause"]
    pd.testing.assert_frame_equal(calm.loc[:2, inputs], changed.loc[:2, inputs], check_dtype=False)
