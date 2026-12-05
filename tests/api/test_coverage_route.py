"""The report's channel coverage section is served per recorded run."""


def test_api_serves_the_coverage_of_a_recorded_run(api, writer, reader):
    record = api.post(
        "/api/v1/analyses/scenario", headers=writer, json={"scenario": "fan_loss", "count": 120}
    ).json()
    response = api.get(f"/api/v1/runs/{record['run_id']}/coverage", headers=reader)
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["physical_diagnosis"] is True and len(body["classes"]) == 10
    assert api.get("/api/v1/runs/RUN-missing/coverage", headers=reader).status_code == 404
