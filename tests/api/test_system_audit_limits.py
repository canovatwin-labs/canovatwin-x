"""System audit (10 December 2026), findings 4, 5 and 8: API limits.

4. A generation start near the ends of Python's calendar overflowed (500).
5. A site CSV dated after the server clock was recorded as site data.
8. The API accepted a site CSV for a synthetic unit; only the panel stopped it.
"""

from datetime import UTC, datetime, timedelta

import pytest

from canovatwin.dataset_intake.upload import MAX_FUTURE_S


def incidents(api, reader):
    return api.get("/api/v1/incidents", headers=reader, params={"limit": 100}).json()["items"]


def site_csv(last: datetime, rows: int = 60) -> str:
    """Inlet only, one row a second, ending at ``last``."""
    lines = ["zaman,giris"]
    for index in range(rows):
        stamp = last - timedelta(seconds=rows - 1 - index)
        lines.append(f"{stamp.isoformat()},{22 + (index % 3) / 10}")
    return "\n".join(lines) + "\n"


def upload(api, writer, text, **extra):
    body = {
        "csv": text,
        "timestamp_column": "zaman",
        "channels": {"inlet_c": {"column": "giris", "unit": "degC"}},
        **extra,
    }
    return api.post("/api/v1/analyses/csv", headers=writer, json=body)


@pytest.mark.parametrize("route", ["scenario", "stream"])
@pytest.mark.parametrize(
    "start",
    [
        "9999-12-31T23:59:00Z",
        "0001-01-01T00:00:00Z",
        "1999-12-31T23:59:59Z",
        "2100-01-01T00:00:00Z",
        "2000-01-01T00:30:00+01:00",
    ],
)
def test_a_start_outside_2000_to_2099_is_refused_not_a_server_error(api, writer, reader, route, start):
    response = api.post(
        f"/api/v1/analyses/{route}", headers=writer, json={"start": start, "profile": "core6"}
    )
    assert response.status_code == 422, response.text
    error = response.json()["error"]
    assert error["code"] == "INVALID_REQUEST"
    assert [issue["location"] for issue in error["issues"]] == [["start"]]
    assert incidents(api, reader) == []


@pytest.mark.parametrize("route", ["scenario", "stream"])
@pytest.mark.parametrize("start", ["2000-01-01T00:00:00Z", "2099-12-31T23:00:00Z"])
def test_starts_at_both_ends_of_the_range_still_run(api, writer, route, start):
    body = {"start": start, "profile": "core6", "count": 600}
    response = api.post(f"/api/v1/analyses/{route}", headers=writer, json=body)
    assert response.status_code == 201, response.text


def test_a_csv_dated_after_the_server_clock_is_refused_in_turkish(api, writer, reader):
    response = upload(api, writer, site_csv(datetime(2099, 11, 1, 8, 0, tzinfo=UTC)))
    assert response.status_code == 422, response.text
    error = response.json()["error"]
    assert error["code"] == "CSV_REJECTED"
    assert error["message"].startswith(
        "Dosyanın son zaman damgası (2099-11-01 08:00:00 UTC) sunucu saatinden"
    )
    assert "yılı ve saat dilimini" in error["message"]
    assert incidents(api, reader) == []


def test_a_wrong_time_zone_that_moves_the_file_ahead_is_refused(api, writer):
    """Istanbul wall-clock times read as UTC run three hours ahead of the server."""
    now = datetime.now(UTC)
    local = (now + timedelta(hours=3)).replace(tzinfo=None, microsecond=0)
    text = site_csv(local.replace(tzinfo=UTC)).replace("+00:00", "")
    refused = upload(api, writer, text, timezone="UTC")
    assert refused.status_code == 422 and refused.json()["error"]["code"] == "CSV_REJECTED"
    accepted = upload(api, writer, text, timezone="Europe/Istanbul")
    assert accepted.status_code == 201, accepted.text


def test_a_small_clock_lead_is_tolerated_and_a_larger_one_is_not(api, writer):
    assert MAX_FUTURE_S == 300
    now = datetime.now(UTC).replace(microsecond=0)
    assert upload(api, writer, site_csv(now + timedelta(seconds=60))).status_code == 201
    assert upload(api, writer, site_csv(now + timedelta(seconds=MAX_FUTURE_S + 60))).status_code == 422


def test_the_whole_file_is_checked_not_only_the_analysed_rows(api, writer):
    """Rows are strictly increasing, so the last row of the file is the latest."""
    text = site_csv(datetime(2099, 1, 1, tzinfo=UTC), rows=200)
    assert upload(api, writer, text, count=30).status_code == 422


def test_a_csv_for_a_synthetic_unit_is_refused_in_turkish(api, writer, reader):
    now = datetime.now(UTC).replace(microsecond=0)
    response = upload(api, writer, site_csv(now), asset_id="synthetic-unit-01")
    assert response.status_code == 422, response.text
    error = response.json()["error"]
    assert error["code"] == "CSV_REJECTED"
    assert error["message"] == (
        "synthetic-unit-01 sentetik bir ünite; CSV yalnız saha ekipmanına yüklenebilir (site-upload-01)."
    )
    assert incidents(api, reader) == []
    assert upload(api, writer, site_csv(now), asset_id="site-upload-01").status_code == 201


@pytest.mark.parametrize("seed", [2**53, -(2**53), 2**63])
def test_a_scenario_seed_beyond_exact_javascript_integers_is_refused(api, writer, reader, seed):
    """Finding 9: the panel reads JSON numbers as doubles; 2^53 + 1 came back as 2^53."""
    response = api.post(
        "/api/v1/analyses/scenario", headers=writer, json={"seed": seed, "profile": "core6", "conditions": {}}
    )
    assert response.status_code == 422, response.text
    assert [issue["location"] for issue in response.json()["error"]["issues"]] == [["seed"]]
    assert incidents(api, reader) == []


def test_the_largest_exact_seed_is_kept(api, writer):
    seed = 2**53 - 1
    response = api.post(
        "/api/v1/analyses/scenario", headers=writer, json={"seed": seed, "profile": "core6", "conditions": {}}
    )
    assert response.status_code == 201, response.text
    assert response.json()["generation"]["seed"] == seed


@pytest.mark.parametrize(
    ("sent", "kept"),
    [
        ("x‮gpj.csv", "xgpj.csv"),
        ("⁧ölçüm⁩ ‏kasım.csv", "ölçüm kasım.csv"),
        ("‮⁦", None),
        ("<b>rapor.csv", "<b>rapor.csv"),  # a "/" would cut the folder part off
    ],
)
def test_direction_controls_are_dropped_from_the_file_name(api, writer, sent, kept):
    """Finding 10: U+202E showed "x‮gpj.csv" as "xvsc.jpg". React shows HTML as text."""
    now = datetime.now(UTC).replace(microsecond=0)
    response = upload(api, writer, site_csv(now), file_name=sent)
    assert response.status_code == 201, response.text
    assert response.json()["upload"]["file_name"] == kept
