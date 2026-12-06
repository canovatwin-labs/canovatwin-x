"""Panel CSV upload: the dataset validator checks it, rejections are Turkish, unmapped
channels are declared unmeasured, and the analysis is recorded like any other."""

from datetime import datetime, timedelta

import pytest
from pydantic import ValidationError

from canovatwin.assets import AssetDefinition
from canovatwin.coverage import CHANNELS
from canovatwin.dataset_intake.models import Channel
from canovatwin.dataset_intake.upload import MAX_UPLOAD_BYTES, check_fahrenheit
from canovatwin.dataset_intake.validator import ParsedCSV
from canovatwin.telemetry import Scenario, generate_case

COLUMNS = {name: f"col_{index}" for index, name in enumerate(CHANNELS)}
UNITS = {
    "humidity_pct": "pct",
    "fan_command_pct": "pct",
    "fan_feedback_pct": "pct",
    "airflow_m3s": "m3/s",
    "it_load_kw": "kW",
    "cooling_kw": "kW",
}


def site_csv(rows=120, channels=CHANNELS, scenario=Scenario.NORMAL, fahrenheit=False):
    samples = generate_case(scenario, count=rows, seed=4).window.samples
    header = ["zaman", *(COLUMNS[name] for name in channels)]
    lines = [",".join(header)]
    for s in samples:
        values = []
        for name in channels:
            value = getattr(s, name)
            if fahrenheit and name == "inlet_c":
                value = value * 9 / 5 + 32
            values.append("" if value is None else repr(value))
        lines.append(",".join([s.timestamp.isoformat(), *values]))
    return "\n".join(lines) + "\n"


def mapping(channels=CHANNELS, fahrenheit=False):
    return {
        name: {
            "column": COLUMNS[name],
            "unit": "degF" if fahrenheit and name == "inlet_c" else UNITS.get(name, "degC"),
        }
        for name in channels
    }


def upload(api, writer, text, channels=CHANNELS, **extra):
    body = {"csv": text, "timestamp_column": "zaman", "channels": mapping(channels), **extra}
    return api.post("/api/v1/analyses/csv", headers=writer, json=body)


def test_a_full_site_csv_is_analysed_and_recorded(api, writer, reader):
    response = upload(api, writer, site_csv())
    assert response.status_code == 201, response.text
    record = response.json()
    window = record["request"]["window"]
    assert window["source"] == "declared_external" and "unmeasured" not in window
    assert len(window["samples"]) == 120 and window["samples"][0]["sample_id"] == "upload-000000"
    assert record["result"]["report"]["status"] == "clear"
    replay = api.post(f"/api/v1/runs/{record['run_id']}/replay", headers=writer).json()
    assert replay["matches"]
    coverage = api.get(f"/api/v1/runs/{record['run_id']}/coverage", headers=reader).json()
    assert coverage["physical_diagnosis"] is True


def test_unmapped_channels_are_declared_unmeasured_and_the_analysis_abstains(api, writer, reader):
    measured = ("inlet_c", "reference_inlet_c", "fan_command_pct", "airflow_m3s")
    response = upload(api, writer, site_csv(channels=measured), channels=measured)
    assert response.status_code == 201, response.text
    record = response.json()
    assert set(record["request"]["window"]["unmeasured"]) == set(CHANNELS) - set(measured)
    assert record["result"]["report"]["status"] == "insufficient_data"
    coverage = api.get(f"/api/v1/runs/{record['run_id']}/coverage", headers=reader).json()
    diagnosable = [c["fault_code"] for c in coverage["classes"] if c["diagnosable"]]
    assert diagnosable == ["FAULT_F03", "FAULT_F08"]


def test_only_the_last_rows_are_analysed_and_units_are_converted(api, writer):
    text = site_csv(rows=200, fahrenheit=True)
    body = {
        "csv": text,
        "timestamp_column": "zaman",
        "channels": mapping(fahrenheit=True),
        "count": 50,
    }
    record = api.post("/api/v1/analyses/csv", headers=writer, json=body).json()
    samples = record["request"]["window"]["samples"]
    assert len(samples) == 50 and samples[0]["sample_id"] == "upload-000150"
    original = generate_case(Scenario.NORMAL, count=200, seed=4).window.samples[150]
    assert samples[0]["inlet_c"] == pytest.approx(original.inlet_c, abs=1e-5)


def broken(text, line, replace):
    lines = text.splitlines()
    lines[line] = replace(lines[line])
    return "\n".join(lines) + "\n"


def first_field(line):
    return line[: line.index(",")]


def rest(line, skip=1):
    parts = line.split(",")
    return ",".join(parts[skip:])


# Line numbers are file lines, as an editor or spreadsheet shows them: the header is line 1.
@pytest.mark.parametrize(
    ("change", "message"),
    [
        (lambda t: t.replace("zaman,", "saat,", 1), "Eşlenen sütun CSV'de yok: zaman."),
        (lambda t: broken(t, 3, lambda line: "dün," + rest(line)), "4. satırdaki zaman damgası ISO 8601"),
        (
            lambda t: broken(t, 4, lambda line: line.replace("+00:00", "", 1)),
            "5. satırdaki zaman damgasında saat dilimi yok",
        ),
        (
            lambda t: broken(t, 5, lambda line: first_field(t.splitlines()[4]) + "," + rest(line)),
            "6. satırın zamanı bir öncekinden ileri değil",
        ),
        (
            lambda t: broken(t, 6, lambda line: first_field(line) + ",abc," + rest(line, 2)),
            "7. satırdaki giriş sıcaklığı değeri sayı değil",
        ),
        (
            lambda t: broken(t, 7, lambda line: line + ",1"),
            "8. satırdaki sütun sayısı başlık satırıyla aynı değil",
        ),
        (lambda t: "\n".join(t.splitlines()[:3]) + "\n", "CSV en az 3 veri satırı içermeli."),
    ],
)
def test_rejections_are_explained_in_turkish(api, writer, change, message):
    response = upload(api, writer, change(site_csv(rows=30)))
    assert response.status_code == 422, response.text
    error = response.json()["error"]
    assert error["code"] == "CSV_REJECTED"
    assert message in error["message"]


def test_mapping_errors_are_explained_in_turkish(api, writer):
    text = site_csv(rows=30)
    body = {"csv": text, "timestamp_column": "zaman", "channels": mapping()}
    body["channels"]["inlet_c"] = {"column": COLUMNS["inlet_c"], "unit": "kW"}
    error = api.post("/api/v1/analyses/csv", headers=writer, json=body).json()["error"]
    assert error["code"] == "CSV_REJECTED"
    assert error["message"].startswith("Giriş sıcaklığı için birim desteklenmiyor: kW")
    body["channels"] = mapping()
    body["channels"]["reference_inlet_c"] = {"column": COLUMNS["inlet_c"], "unit": "degC"}
    error = api.post("/api/v1/analyses/csv", headers=writer, json=body).json()["error"]
    assert error["message"] == "Her CSV sütunu yalnız bir kanala (veya zaman damgasına) eşlenebilir."


def test_limits_are_enforced(api, writer, reader):
    assert upload(api, writer, site_csv(rows=30), asset_id="not-configured").status_code == 422
    assert upload(api, writer, site_csv(rows=30), count=601).status_code == 422
    huge = "x" * (MAX_UPLOAD_BYTES + 1)
    assert upload(api, writer, huge).status_code in (413, 422)
    assert api.post("/api/v1/analyses/csv", headers=reader, json={}).status_code == 403


# --- Turkish site exports (application 0.24.0) ------------------------------------------


def turkish(text):
    """The same file as a Turkish spreadsheet saves it: semicolons and decimal commas."""
    return (
        "\n".join(
            ";".join(field.replace(".", ",") for field in line.split(",")) for line in text.splitlines()
        )
        + "\n"
    )


def naive(text):
    return text.replace("+00:00", "")


def test_semicolon_and_decimal_comma_read_the_same_values(api, writer):
    text = site_csv(rows=60)
    plain = upload(api, writer, text).json()
    response = upload(api, writer, turkish(text), delimiter=";", decimal=",")
    assert response.status_code == 201, response.text
    record = response.json()
    assert record["request"]["window"]["samples"] == plain["request"]["window"]["samples"]
    assert record["upload"]["delimiter"] == ";" and record["upload"]["decimal"] == ","


@pytest.mark.parametrize(
    ("text", "options", "message"),
    [
        (
            turkish,
            {},
            "Sütunlar noktalı virgülle ayrılmış görünüyor; sütun ayırıcı olarak noktalı virgülü seçin.",
        ),
        (
            lambda t: broken(turkish(t), 3, lambda line: line.replace(";", ";1.", 1)),
            {"delimiter": ";", "decimal": ","},
            "4. satırdaki giriş sıcaklığı değeri sayı değil (ondalık ayırıcı virgül, örnek 22,5; binlik "
            "ayırıcı kullanmayın).",
        ),
        (naive, {}, "yüklerken saat dilimini seçin"),
        (naive, {"timezone": "Mars/Olympus_Mons"}, "Saat dilimi tanınmıyor: Mars/Olympus_Mons."),
    ],
)
def test_format_rejections_say_what_to_choose(api, writer, text, options, message):
    response = upload(api, writer, text(site_csv(rows=30)), **options)
    assert response.status_code == 422, response.text
    assert message in response.json()["error"]["message"]


@pytest.mark.parametrize("options", [{"decimal": ","}, {"timezone": "../../etc/passwd"}, {"timezone": "TRT"}])
def test_impossible_format_options_are_refused_before_reading(api, writer, options):
    response = upload(api, writer, site_csv(rows=30), **options)
    assert response.status_code == 422 and response.json()["error"]["code"] == "INVALID_REQUEST"


def test_offset_less_times_are_read_in_the_chosen_zone(api, writer):
    text = site_csv(rows=30)
    aware = upload(api, writer, text).json()["request"]["window"]["samples"]
    local = upload(api, writer, naive(text), timezone="Europe/Istanbul")
    assert local.status_code == 201, local.text
    samples = local.json()["request"]["window"]["samples"]
    # 00:00 on the Istanbul wall clock is 21:00 UTC the day before.
    first_aware = datetime.fromisoformat(aware[0]["timestamp"])
    assert datetime.fromisoformat(samples[0]["timestamp"]) == first_aware - timedelta(hours=3)
    # Times that carry an offset keep it whatever zone is chosen.
    kept = upload(api, writer, text, timezone="Europe/Istanbul").json()
    assert kept["request"]["window"]["samples"] == aware
    assert local.json()["upload"]["timezone"] == "Europe/Istanbul"


def test_a_celsius_column_holding_fahrenheit_gets_a_hint(api, writer):
    response = upload(api, writer, site_csv(rows=60, fahrenheit=True))
    assert response.status_code == 422, response.text
    message = response.json()["error"]["message"]
    assert message.startswith("Giriş sıcaklığı sütunu °C seçili ama değerler °F olabilir: ortanca ")
    assert message.endswith("Birimi °F seçip yeniden yükleyin.")


def test_warm_return_air_in_celsius_is_not_taken_for_fahrenheit():
    parsed = ParsedCSV(rows=[{"return_c": 48.0 + i % 5} for i in range(30)], invalid={"return_c": 0})
    check_fahrenheit(parsed, {"return_c": Channel(column="r", unit="degC")})


def test_the_record_keeps_the_file_name_and_how_much_was_analysed(api, writer, reader):
    response = upload(api, writer, site_csv(rows=200), count=50, file_name="C:\\exports\\ünite 3; ocak.csv")
    assert response.status_code == 201, response.text
    record = response.json()
    assert record["upload"] == {
        "file_name": "ünite 3; ocak.csv",
        "total_rows": 200,
        "analyzed_rows": 50,
        "delimiter": ",",
        "decimal": ".",
        "timezone": None,
    }
    listed = api.get("/api/v1/incidents", headers=reader).json()["items"]
    assert listed[0]["latest_source_name"] == "ünite 3; ocak.csv"
    replay = api.post(f"/api/v1/runs/{record['run_id']}/replay", headers=writer).json()
    assert replay["matches"] and replay["record"]["upload"] == record["upload"]
    assert upload(api, writer, site_csv(rows=30), file_name="a\x00.csv").status_code == 422


def test_scenario_runs_carry_no_upload_and_list_no_file(api, writer, reader):
    api.post("/api/v1/analyses/scenario", headers=writer, json={"scenario": "normal"})
    item = api.get("/api/v1/incidents", headers=reader).json()["items"][0]
    assert item["latest_source_name"] is None


def test_an_asset_may_name_its_time_zone():
    assert AssetDefinition(asset_id="site-1", name="Ünite", location="İstanbul", timezone="Europe/Istanbul")
    for bad in ("Istanbul", "Europe/Nowhere", "../zoneinfo/UTC"):
        with pytest.raises(ValidationError):
            AssetDefinition(asset_id="site-1", name="Ünite", location="İstanbul", timezone=bad)


def test_a_clean_four_channel_site_file_is_a_calm_closed_result(api, writer, reader):
    """Buyer round 3, A1 and A2: the clean 4-channel file the buyer uploaded was always
    "insufficient data" in an open incident."""
    four = ("inlet_c", "return_c", "supply_c", "it_load_kw")
    response = upload(api, writer, site_csv(channels=four), channels=four)
    assert response.status_code == 201, response.text
    report = response.json()["result"]["report"]
    assert report["status"] == "insufficient_data"
    assert [o["code"] for o in report["observations"]] == ["PARTIAL_CLEAR", "QUALITY_UNMEASURED_CHANNELS"]
    assert report["summary"].startswith("Ölçülen kanallarda belirti yok (kısmi kapsam)")
    incident = api.get(f"/api/v1/incidents/{report['incident_id']}", headers=reader).json()
    assert incident["status"] == "closed" and incident["auto_closed"] is True
    assert incident["latest_observation_codes"] == ["PARTIAL_CLEAR", "QUALITY_UNMEASURED_CHANNELS"]
    assert api.get("/api/v1/incidents?pending=true", headers=reader).json()["items"] == []


def test_uploads_default_to_the_site_asset_and_unknown_assets_are_refused_in_turkish(api, writer):
    """Buyer round 3, A5."""
    record = upload(api, writer, site_csv()).json()
    assert record["request"]["window"]["asset_id"] == "site-upload-01"
    refused = upload(api, writer, site_csv(), asset_id="unknown-unit")
    assert refused.status_code == 422
    assert refused.json()["error"] == {
        "code": "CSV_REJECTED",
        "message": "Ekipman yapılandırmada tanımlı değil: unknown-unit.",
        "issues": [],
    }
