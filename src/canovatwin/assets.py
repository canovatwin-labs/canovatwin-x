"""Versioned asset definitions (synthetic twins and site data) and history inventory contracts."""

from typing import Literal

from pydantic import AwareDatetime, Field, field_validator, model_validator

from .analysis.quality import BOUNDS
from .contracts import Contract, Identifier
from .operating import OperatingConditions
from .timezones import TIMEZONE_PATTERN, load_zone

DEFAULT_ASSET = "synthetic-unit-01"
# Application 0.25.0: where uploaded site files go unless another site asset is chosen.
SITE_ASSET = "site-upload-01"


class AssetAnalysis(Contract):
    """Per-site analysis constants, read from the asset configuration.

    Every field left empty keeps the engine default (10 kW cooling, 2,5 m³/s airflow,
    27 °C inlet, …), so a configuration without this block analyses exactly as before.
    The synthetic twin is a 10 kW unit: changing capacity or airflow on a synthetic
    asset makes its own scenarios disagree with the analysis. The values are for site
    data sent through the API or uploaded as CSV.
    """

    nominal_cooling_kw: float | None = Field(default=None, gt=0, le=10000)
    nominal_airflow_m3s: float | None = Field(default=None, gt=0, le=100)
    temperature_resolution_c: float | None = Field(default=None, gt=0, le=5)
    high_inlet_c: float | None = Field(default=None, ge=15, le=45)
    temperature_rise_c: float | None = Field(default=None, gt=0, le=10)
    sensor_disagreement_c: float | None = Field(default=None, gt=0, le=10)
    capacity_use_ratio: float | None = Field(default=None, gt=0, le=1)

    def policy_overrides(self) -> dict[str, float]:
        """The policy fields this site sets; empty when every value is the engine default."""
        return self.model_dump(exclude_none=True)


class AssetDefinition(Contract):
    asset_id: str = Field(pattern=r"^[A-Za-z0-9_-]{1,100}$")
    name: str = Field(min_length=1, max_length=100)
    location: str = Field(min_length=1, max_length=100)
    # "synthetic": the twin generates the data and synthetic scenarios run on it. "site"
    # (application 0.25.0): data comes only from CSV uploads or the API; synthetic scenarios
    # and streams are refused, so site and synthetic records never share an asset. A site
    # asset has no twin model.
    source: Literal["synthetic", "site"] = "synthetic"
    model: Literal["single-zone-10kW"] | None = "single-zone-10kW"
    expected_interval_s: Literal[1] = 1
    default_conditions: OperatingConditions = OperatingConditions()
    analysis: AssetAnalysis = AssetAnalysis()
    # The site's zone for CSV timestamps exported without an offset, e.g. "Europe/Istanbul".
    # The panel pre-selects it on upload; None leaves the choice to the person uploading.
    timezone: str | None = Field(default=None, pattern=TIMEZONE_PATTERN, max_length=64)

    @field_validator("timezone")
    @classmethod
    def known_zone(cls, value: str | None) -> str | None:
        if value is not None:
            load_zone(value)
        return value

    @model_validator(mode="before")
    @classmethod
    def site_without_twin(cls, data):
        if isinstance(data, dict) and data.get("source") == "site":
            return {"model": None, **data}
        return data

    @model_validator(mode="after")
    def twin_only_for_synthetic(self):
        if (self.source == "site") != (self.model is None):
            raise ValueError("A synthetic asset needs the twin model; a site asset has none")
        return self


DEFAULT_ASSETS = (
    AssetDefinition(asset_id=DEFAULT_ASSET, name="Pilot soğutma ünitesi 01", location="Sentetik pilot alan"),
    AssetDefinition(
        asset_id="synthetic-unit-02",
        name="Pilot soğutma ünitesi 02",
        location="Sentetik pilot alan",
        default_conditions=OperatingConditions(workload="batch", baseline_load_kw=6),
    ),
    AssetDefinition(
        asset_id=SITE_ASSET,
        name="Saha verisi (yüklenen)",
        location="Panelden yüklenen CSV dosyaları",
        source="site",
    ),
)


class AssetRollup(Contract):
    asset_id: Identifier
    incident_count: int = Field(ge=0)
    open_incident_count: int = Field(ge=0)
    run_count: int = Field(ge=0)
    latest_run_id: Identifier | None
    last_recorded_at: AwareDatetime | None


class AssetSummary(AssetRollup):
    definition: AssetDefinition | None = None


class ChannelDefinition(Contract):
    field: str
    name: str
    unit: str
    illustrative_min: float
    illustrative_max: float


CHANNEL_NAMES = {
    "inlet_c": ("Giriş sıcaklığı", "°C"),
    "reference_inlet_c": ("Referans giriş sıcaklığı", "°C"),
    "return_c": ("Dönüş sıcaklığı", "°C"),
    "supply_c": ("Besleme sıcaklığı", "°C"),
    "ambient_c": ("Ortam sıcaklığı", "°C"),
    "humidity_pct": ("Bağıl nem", "%"),
    "fan_command_pct": ("Fan komutu", "%"),
    "fan_feedback_pct": ("Fan geri bildirimi", "%"),
    "airflow_m3s": ("Hava debisi", "m³/sn"),
    "it_load_kw": ("IT yükü", "kW"),
    "cooling_kw": ("Termal soğutma gücü", "kW"),
}
CHANNELS = tuple(
    ChannelDefinition(
        field=field,
        name=CHANNEL_NAMES[field][0],
        unit=CHANNEL_NAMES[field][1],
        illustrative_min=low,
        illustrative_max=high,
    )
    for field, (low, high) in BOUNDS.items()
)


class AssetDetail(Contract):
    catalog_version: Literal["catalog-1.0"] = "catalog-1.0"
    asset: AssetSummary
    channels: tuple[ChannelDefinition, ...] = CHANNELS
