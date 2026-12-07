import { useEffect, useMemo, useState } from 'react';
import type { ApiClient } from './api/client';
import type { Schema } from './api/types';
import type { Session } from './App';
import { Badge, Empty, ErrorNotice, Loading, PageHeading, Pager, Stat } from './components';
import { useLoad } from './hooks';
import { assetKind, date, number, reportState } from './labels';
import { TelemetryChart } from './Telemetry';

const CARD_KIND = {
  synthetic: 'YAPILANDIRILMIŞ / SENTETİK',
  site: 'SAHA VERİSİ',
  observed: 'YALNIZCA GEÇMİŞTE GÖZLENDİ',
} as const;

type Analysis = Schema['AssetAnalysis'];
/** Engine defaults for the per-site analysis settings (policy.py, docs/ASSETS.md);
 * tests/api/test_panel_contract.py keeps them equal to the policy. */
export const ANALYSIS_DEFAULTS = {
  nominal_cooling_kw: 10,
  nominal_airflow_m3s: 2.5,
  temperature_resolution_c: null,
  high_inlet_c: 27,
  temperature_rise_c: 1,
  sensor_disagreement_c: 2,
  capacity_use_ratio: 0.7,
} as const satisfies Required<Analysis>;
const SETTINGS: [keyof Analysis, string, (value: number) => string][] = [
  ['nominal_cooling_kw', 'Soğutma kapasitesi', (v) => `${number(v)} kW`],
  ['temperature_resolution_c', 'Sıcaklık çözünürlüğü', (v) => `${number(v)} °C`],
  ['nominal_airflow_m3s', 'Anma hava debisi', (v) => `${number(v)} m³/sn`],
  ['high_inlet_c', 'Yüksek giriş eşiği', (v) => `${number(v)} °C`],
  ['temperature_rise_c', 'Anlamlı sıcaklık artışı', (v) => `${number(v)} °C`],
  ['sensor_disagreement_c', 'İzinli sensör farkı', (v) => `${number(v)} °C`],
  ['capacity_use_ratio', 'Kapasite notu eşiği', (v) => `%${number(v * 100, 0)} yük`],
];
const COMPACT: (keyof Analysis)[] = ['nominal_cooling_kw', 'temperature_resolution_c'];

/** The analysis settings an asset's records are judged with, and where each comes from. */
export function SiteSettings({
  definition,
  compact = false,
}: {
  definition: Schema['AssetDefinition'];
  compact?: boolean;
}) {
  const rows = compact ? SETTINGS.filter(([key]) => COMPACT.includes(key)) : SETTINGS;
  return (
    <div role="group" aria-label={`${definition.name} analiz ayarları`}>
      <dl className="site-settings">
        {rows.map(([key, name, show]) => {
          const own = definition.analysis[key];
          const value = own ?? ANALYSIS_DEFAULTS[key];
          return (
            <div key={key}>
              <dt>{name}</dt>
              <dd>
                {value == null ? 'tanımsız' : show(value)}
                <small>{own != null ? ' · tesis ayarı' : ' · motor varsayılanı'}</small>
              </dd>
            </div>
          );
        })}
        <div>
          <dt>Saat dilimi</dt>
          <dd>
            {definition.timezone ?? 'tanımsız'}
            <small>
              {definition.timezone ? ' · ofsetsiz CSV zamanları için' : ' · CSV yüklerken seçilir'}
            </small>
          </dd>
        </div>
      </dl>
    </div>
  );
}

const CONFIGURED_ONLY =
  'Ekipman eklemek veya ayarlarını değiştirmek panelden yapılamaz: API yapılandırma dosyasının ' +
  '"assets" alanına yazılır ve sunucu yeniden başlatılınca yüklenir (docs/ASSETS.md).';

/**
 * A configured asset to record an analysis under. ``source`` keeps the list to one kind:
 * synthetic scenarios run on synthetic units, uploaded files go to site assets. An empty
 * ``value`` (or an asset of the other kind) picks the first matching asset. With no site
 * asset configured, uploads may go to any configured asset, as before application 0.25.0.
 */
export function AssetSelector({
  api,
  value,
  onSelect,
  onReady,
  disabled,
  source,
  id = 'selected-asset',
  title = 'Ekipman',
}: {
  api: ApiClient;
  value: string;
  onSelect: (asset: Schema['AssetDefinition']) => void;
  onReady: (ready: boolean) => void;
  disabled: boolean;
  source?: Schema['AssetDefinition']['source'];
  id?: string;
  title?: string;
}) {
  const [refresh, setRefresh] = useState(0);
  const loaded = useLoad(() => api.assets(0, true), [api, refresh]);
  const all = useMemo(
    () => loaded.data?.items.flatMap((item) => (item.definition ? [item.definition] : [])) ?? [],
    [loaded.data],
  );
  const matching = source ? all.filter((item) => item.source === source) : all;
  const noSiteAsset = source === 'site' && matching.length === 0;
  const options = noSiteAsset ? all : matching;
  const known = all.some((item) => item.asset_id === value);
  const selected =
    options.find((item) => item.asset_id === value) ??
    (value === '' || known ? options[0] : undefined);
  useEffect(() => {
    onReady(Boolean(selected) && !loaded.loading && loaded.error === undefined);
    if (selected && !loaded.loading) onSelect(selected);
    // Only a new catalog (or a different pick) selects again.
  }, [selected, loaded.loading, loaded.error, onReady, onSelect]);
  if (loaded.error !== undefined)
    return <ErrorNotice error={loaded.error} retry={() => setRefresh((v) => v + 1)} />;
  if (loaded.loading) return <Loading />;
  if (!selected)
    return (
      <p className="notice danger" role="alert">
        Seçilen ekipman yapılandırılmış katalogda yok. Varlık kataloğundan bir sentetik ünite seçin.
      </p>
    );
  return (
    <>
      <label htmlFor={id}>{title}</label>
      <select
        id={id}
        disabled={disabled}
        value={selected.asset_id}
        onChange={(event) => {
          const picked = options.find((item) => item.asset_id === event.target.value);
          if (picked) onSelect(picked);
        }}
      >
        {options.map((item) => (
          <option key={item.asset_id} value={item.asset_id}>
            {item.name} · {item.asset_id}
          </option>
        ))}
      </select>
      {noSiteAsset && (
        <small className="hint">
          Yapılandırmada saha ekipmanı yok; dosya seçilen üniteye kaydedilir. Saha verisini sentetik
          kayıtlardan ayırmak için "source": "site" olan bir ekipman tanımlayın (docs/ASSETS.md).
        </small>
      )}
    </>
  );
}

export function AssetList({ api }: { api: ApiClient }) {
  const [offset, setOffset] = useState(0);
  const [refresh, setRefresh] = useState(0);
  const loaded = useLoad(() => api.assets(offset), [api, offset, refresh]);
  return (
    <>
      <PageHeading
        kicker="VARLIK / ÖLÇÜM KATALOĞU"
        title="Ekipmanlar"
        action={
          <button
            className="secondary"
            disabled={loaded.loading}
            onClick={() => setRefresh((v) => v + 1)}
          >
            Yenile
          </button>
        }
      >
        Yapılandırılmış sentetik üniteler, yüklenen saha verisinin ekipmanları ve geçmiş kayıtlarda
        gözlenen ekipmanlar. Sayaçlar seçilen ekipmanın kayıtlarından hesaplanır.
      </PageHeading>
      {loaded.loading ? (
        <Loading />
      ) : loaded.error !== undefined ? (
        <ErrorNotice error={loaded.error} retry={() => setRefresh((v) => v + 1)} />
      ) : (
        loaded.data && (
          <>
            <div className="asset-grid">
              {loaded.data.items.map((item) => (
                <article className="card asset-card" key={item.asset_id}>
                  <div className="section-heading">
                    <span className="eyebrow">{CARD_KIND[assetKind(item.definition)]}</span>
                    <span className="badge neutral">
                      {item.run_count ? 'Kayıt var' : 'Henüz ölçüm yok'}
                    </span>
                  </div>
                  <h2>
                    <a href={`#/assets/${encodeURIComponent(item.asset_id)}`}>
                      {item.definition?.name ?? item.asset_id}
                    </a>
                  </h2>
                  <p className="mono muted">{item.asset_id}</p>
                  <p>{item.definition?.location ?? 'Konum ve fiziksel model tanımlanmamış'}</p>
                  {item.definition && <SiteSettings definition={item.definition} compact />}
                  <div className="asset-counts">
                    <span>
                      <b>{item.incident_count}</b> olay
                    </span>
                    <span>
                      <b>{item.open_incident_count}</b> açık / incelenen
                    </span>
                    <span>
                      <b>{item.run_count}</b> çalışma
                    </span>
                  </div>
                  <small>
                    Son kayıt: {item.last_recorded_at ? date(item.last_recorded_at) : '—'}
                  </small>
                </article>
              ))}
            </div>
            <Pager
              name="Ekipmanlar"
              offset={offset}
              count={loaded.data.items.length}
              onChange={setOffset}
            />
          </>
        )
      )}
      <p className="notice neutral">
        Her sentetik ünite aynı tek bölgeli modelin bağımsız koşumudur. Üniteler arasında ısıl
        etkileşim veya gerçek PLC bağlantısı kurulmaz. Saha ekipmanı yalnız panelden yüklenen
        dosyaları tutar; sentetik senaryo onda çalışmaz. Geçmişte gözlenen bir kimlik, fiziksel
        ekipman kaydı olarak doğrulanmış sayılmaz. {CONFIGURED_ONLY}
      </p>
    </>
  );
}

export function AssetWorkspace({ session, id }: { session: Session; id: string }) {
  const [offset, setOffset] = useState(0);
  const [refresh, setRefresh] = useState(0);
  const loaded = useLoad(async () => {
    const detail = await session.api.asset(id);
    const [incidents, record] = await Promise.all([
      session.api.assetIncidents(id, offset),
      detail.asset.latest_run_id
        ? session.api.run(detail.asset.latest_run_id)
        : Promise.resolve(undefined),
    ]);
    if (record && record.request.window.asset_id !== id)
      throw new Error('Ekipman ile kayıt uyuşmuyor. İnceleme gerekli.');
    return { detail, incidents, record };
  }, [session.api, id, offset, refresh]);
  const content = loaded.data;
  const asset = content?.detail.asset;
  return (
    <>
      <a className="back-link" href="#/assets">
        ← Ekipmanlar
      </a>
      <PageHeading
        kicker="EKİPMAN İNCELEMESİ"
        title={asset?.definition?.name ?? id}
        action={
          <button
            className="secondary"
            disabled={loaded.loading}
            onClick={() => setRefresh((v) => v + 1)}
          >
            Yenile
          </button>
        }
      >
        Ölçüm sözleşmesi, son kayıtlı pencere ve bu ekipmana ait inceleme geçmişi.
      </PageHeading>
      {loaded.loading ? (
        <Loading />
      ) : loaded.error !== undefined ? (
        <ErrorNotice error={loaded.error} retry={() => setRefresh((v) => v + 1)} />
      ) : (
        content &&
        asset && (
          <>
            <div className="stats">
              <Stat
                title="Olay"
                value={asset.incident_count}
                detail="Yalnızca bu ekipmanın tüm kayıtları"
              />
              <Stat
                title="Açık / incelenen"
                value={asset.open_incident_count}
                detail="Kapatılmamış incelemeler"
              />
              <Stat title="Çalışma" value={asset.run_count} detail="Yeniden analizler dahil" />
            </div>
            <section className="card">
              <div className="section-heading">
                <div>
                  <h2>{asset.asset_id}</h2>
                  <p className="muted">
                    {asset.definition?.source === 'site'
                      ? `${asset.definition.location} · saha verisi · yalnız yüklenen dosyalar, model yok`
                      : asset.definition
                        ? `${asset.definition.location} · 1 sn örnekleme · bağımsız sentetik model`
                        : 'Yalnızca geçmişte gözlenmiş kimlik; yapılandırılmış fiziksel model yok.'}
                  </p>
                </div>
                <div className="actions">
                  {asset.definition && (
                    <>
                      <a className="button primary" href={`#/new?asset=${encodeURIComponent(id)}`}>
                        {asset.definition.source === 'site'
                          ? 'Bu ekipmana dosya yükle'
                          : 'Bu ekipmanda analiz'}
                      </a>
                      {asset.definition.source !== 'site' && (
                        <a
                          className="button secondary"
                          href={`#/stream?asset=${encodeURIComponent(id)}`}
                        >
                          Aktarım deneyi
                        </a>
                      )}
                    </>
                  )}
                  {content.record && (
                    <a
                      className="button secondary"
                      href={`#/incidents/${content.record.result.incident_id}`}
                    >
                      Son rapor
                    </a>
                  )}
                </div>
              </div>
              {content.record ? (
                <>
                  <p className="notice neutral">
                    Kayıtlı pencere · {date(content.record.recorded_at)}. Canlı ölçüm değildir.
                  </p>
                  <TelemetryChart samples={content.record.request.window.samples} />
                </>
              ) : (
                <Empty>Bu ekipman için henüz kaydedilmiş bir ölçüm penceresi yok.</Empty>
              )}
            </section>
            {asset.definition && (
              <section className="card asset-section" aria-labelledby="site-settings-title">
                <h2 id="site-settings-title">Analiz ayarları</h2>
                <p className="muted">
                  Bu ekipmana yüklenen veya gönderilen saha verisi bu değerlerle incelenir. Her
                  kayıt kullandığı ayarları saklar; ayar sonradan değişse de yeniden analiz
                  kayıttakini kullanır. {CONFIGURED_ONLY}
                </p>
                <SiteSettings definition={asset.definition} />
              </section>
            )}
            <section className="card asset-section">
              <h2>Ölçüm sözleşmesi ve son pencere</h2>
              <p className="muted">
                Kanonik birimler. Gösterilen sınırlar örnek veri kalite aralıklarıdır; üretici
                emniyet sınırı değildir. Eksik ölçümler doldurulmaz.
              </p>
              <div className="table-scroll">
                <table>
                  <thead>
                    <tr>
                      <th>Ölçüm / etiket</th>
                      <th>Birim</th>
                      <th>Örnek aralık</th>
                      <th>Son değer</th>
                      <th>Pencerede eksik</th>
                    </tr>
                  </thead>
                  <tbody>
                    {content.detail.channels.map((channel) => {
                      const samples = content.record?.request.window.samples;
                      const key = channel.field as keyof NonNullable<typeof samples>[number];
                      const last = samples?.at(-1)?.[key];
                      return (
                        <tr key={channel.field}>
                          <td>
                            {channel.name}
                            <small className="mono">{channel.field}</small>
                          </td>
                          <td>{channel.unit}</td>
                          <td>
                            {channel.illustrative_min}–{channel.illustrative_max}
                          </td>
                          <td>{typeof last === 'number' ? number(last) : '—'}</td>
                          <td>
                            {samples
                              ? `${samples.filter((sample) => sample[key] == null).length} / ${samples.length}`
                              : '—'}
                          </td>
                        </tr>
                      );
                    })}
                  </tbody>
                </table>
              </div>
            </section>
            <section className="card asset-section">
              <h2>Bu ekipmanın olayları</h2>
              {content.incidents.items.length ? (
                <div className="table-scroll">
                  <table>
                    <thead>
                      <tr>
                        <th>Olay</th>
                        <th>İnceleme</th>
                        <th>Son rapor</th>
                        <th>Çalışma</th>
                      </tr>
                    </thead>
                    <tbody>
                      {content.incidents.items.map((incident) => (
                        <tr key={incident.incident_id}>
                          <td>
                            <a className="mono" href={`#/incidents/${incident.incident_id}`}>
                              {incident.incident_id}
                            </a>
                          </td>
                          <td>
                            <Badge value={incident.status} />
                          </td>
                          <td>
                            <Badge
                              value={reportState(
                                incident.latest_report_status,
                                incident.latest_observation_codes,
                              )}
                            />
                          </td>
                          <td>{incident.run_count}</td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              ) : (
                <Empty>Bu sayfada ekipmana ait olay yok.</Empty>
              )}
              <Pager
                name="Ekipman olayları"
                count={content.incidents.items.length}
                offset={offset}
                onChange={setOffset}
              />
            </section>
          </>
        )
      )}
    </>
  );
}
