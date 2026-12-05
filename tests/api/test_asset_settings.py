"""Per-site analysis constants are read from the asset configuration."""

import pytest
from fastapi.testclient import TestClient
from pydantic import SecretStr

from canovatwin.api.app import create_app
from canovatwin.api.settings import APISettings
from canovatwin.assets import DEFAULT_ASSETS, AssetDefinition
from canovatwin.policy import Policy

SITE = AssetDefinition.model_validate(
    {
        "asset_id": "site-crah-07",
        "name": "CRAH 07",
        "location": "Salon B",
        "analysis": {
            "nominal_cooling_kw": 20,
            "temperature_resolution_c": 0.5,
            "high_inlet_c": 25,
            "temperature_rise_c": 1.5,
            "capacity_use_ratio": 0.8,
        },
    }
)


@pytest.fixture
def configured(tmp_path):
    settings = APISettings(
        database=tmp_path / "history.sqlite3",
        read_token=SecretStr("reader-token-" + "R" * 32),
        write_token=SecretStr("writer-token-" + "W" * 32),
        assets=(*DEFAULT_ASSETS, SITE),
    )
    headers = {"Authorization": "Bearer " + settings.write_token.get_secret_value()}
    with TestClient(create_app(settings), raise_server_exceptions=False) as client:
        yield client, headers


def scenario(client, headers, asset_id, **extra):
    response = client.post(
        "/api/v1/analyses/scenario",
        headers=headers,
        json={"asset_id": asset_id, "scenario": "normal", "count": 120, "seed": 3, **extra},
    )
    assert response.status_code == 201, response.text
    return response.json()


def test_a_configured_site_is_analysed_with_its_own_constants(configured):
    client, headers = configured
    record = scenario(client, headers, "site-crah-07", profile="core6")
    policy = record["policy"]
    assert policy["nominal_cooling_kw"] == 20
    assert policy["temperature_resolution_c"] == 0.5
    assert policy["high_inlet_c"] == 25 and policy["temperature_rise_c"] == 1.5
    assert policy["capacity_use_ratio"] == 0.8
    # Everything the site did not set stays at the engine default.
    assert policy["nominal_airflow_m3s"] == Policy().nominal_airflow_m3s
    assert policy["max_agents"] == Policy().max_agents


def test_unconfigured_assets_keep_the_default_policy_exactly(configured):
    client, headers = configured
    core = scenario(client, headers, "synthetic-unit-01", profile="core6")
    assert core["policy"] == Policy().model_dump(mode="json")
    full = scenario(client, headers, "synthetic-unit-01")
    assert full["policy"] == Policy(max_agents=12, max_tool_calls=12).model_dump(mode="json")


def test_an_explicit_policy_override_wins_over_the_site_settings(configured):
    client, headers = configured
    window = scenario(client, headers, "site-crah-07", profile="core6")["request"]
    response = client.post(
        "/api/v1/analyses",
        headers=headers,
        json={"request": window, "policy": {"high_inlet_c": 30}},
    )
    assert response.status_code == 201, response.text
    policy = response.json()["policy"]
    assert policy["high_inlet_c"] == 30 and policy["nominal_cooling_kw"] == 20


def test_site_settings_are_listed_with_the_asset(configured):
    client, headers = configured
    detail = client.get("/api/v1/assets/detail", params={"asset_id": "site-crah-07"}, headers=headers)
    assert detail.status_code == 200, detail.text
    analysis = detail.json()["asset"]["definition"]["analysis"]
    assert analysis["nominal_cooling_kw"] == 20 and analysis["sensor_disagreement_c"] is None


def test_invalid_site_settings_are_refused():
    with pytest.raises(ValueError):
        AssetDefinition.model_validate(
            {"asset_id": "x", "name": "x", "location": "x", "analysis": {"capacity_use_ratio": 1.5}}
        )
    with pytest.raises(ValueError):
        AssetDefinition.model_validate(
            {"asset_id": "x", "name": "x", "location": "x", "analysis": {"unknown_limit": 1}}
        )
