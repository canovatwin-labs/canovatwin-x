import { useState } from 'react';
import type { ApiClient } from './api/client';
import { Badge, Empty, ErrorNotice, Loading, PageHeading } from './components';
import { useLoad } from './hooks';
import { assetKind, date, likelyCause, reportState } from './labels';

const UNIT_KIND = {
  synthetic: 'SANAL ÜNİTE',
  site: 'SAHA VERİSİ',
  observed: 'GÖZLENEN KİMLİK',
} as const;

export function Operations({ api }: { api: ApiClient }) {
  const [refresh, setRefresh] = useState(0);
  const state = useLoad(async () => {
    const [assets, incidents] = await Promise.all([api.assets(), api.incidents('')]);
    return { assets, incidents };
  }, [api, refresh]);
  const data = state.data;
  const open = data?.incidents.items.filter((incident) => incident.status !== 'closed').length ?? 0;
  const closed = (data?.incidents.items.length ?? 0) - open;
  return (
    <div className="operations-page">
      <PageHeading
        kicker="CANOVATWIN / OPERASYON MERKEZİ"
        title="Soğutma operasyonlarına genel bakış"
        action={
          <div className="actions">
            <button
              className="secondary"
              disabled={state.loading}
              onClick={() => setRefresh((value) => value + 1)}
            >
              Görünümü yenile
            </button>
            <a className="button primary" href="#/new">
              Yeni deney başlat ↗
            </a>
          </div>
        }
      >
        Kayıtlı ekipmanlar, ölçümler ve inceleme akışı. Sentetik pilot · Canlı tesis bağlantısı yok.
      </PageHeading>
      {state.loading ? (
        <Loading />
      ) : state.error ? (
        <ErrorNotice error={state.error} retry={() => setRefresh((value) => value + 1)} />
      ) : (
        data && (
          <>
            <div className="ops-grid">
              <section className="card fleet-panel">
                <div className="section-heading">
                  <div>
                    <p className="eyebrow">EKİPMAN GEZGİNİ</p>
                    <h2>Ekipman filosu</h2>
                    <small className="muted">
                      {data.assets.items.length} ekipman ·{' '}
                      {data.assets.items.reduce((sum, asset) => sum + asset.run_count, 0)} kayıtlı
                      analiz
                    </small>
                  </div>
                  <a href="#/assets">Tüm ekipmanlar ↗</a>
                </div>
                <p className="muted">
                  Sanal ünite kartları dijital ikizin modelleridir; saha verisi kartı panelden
                  yüklenen dosyaları toplar. Hiçbiri fiziksel tesis topolojisi değildir.
                </p>
                {data.assets.items.length ? (
                  <div className="fleet-map">
                    {data.assets.items.map((asset) => (
                      <a
                        className="fleet-unit"
                        key={asset.asset_id}
                        href={`#/assets/${encodeURIComponent(asset.asset_id)}`}
                      >
                        <div className="unit-top">
                          <span
                            className={`status-light ${asset.latest_run_id ? 'recorded' : ''}`}
                          />
                          <span>{asset.latest_run_id ? 'KAYIT VAR' : 'ÖLÇÜM BEKLENİYOR'}</span>
                          <span className="unit-model">
                            {UNIT_KIND[assetKind(asset.definition)]}
                          </span>
                        </div>
                        <div className="rack-visual" aria-hidden="true">
                          {[0, 1, 2, 3].map((i) => (
                            <div key={i}>
                              <i />
                              <i />
                              <span />
                            </div>
                          ))}
                        </div>
                        <h3>{asset.definition?.name ?? asset.asset_id}</h3>
                        <span className="mono">{asset.asset_id}</span>
                        <div className="unit-metrics">
                          <span>
                            <strong>{asset.run_count}</strong> koşum
                          </span>
                          <span>
                            <strong>{asset.open_incident_count}</strong> açık olay
                          </span>
                        </div>
                        <small>
                          {asset.last_recorded_at
                            ? `Son kayıt ${date(asset.last_recorded_at)}`
                            : 'Henüz ölçüm kaydedilmedi'}
                        </small>
                      </a>
                    ))}
                  </div>
                ) : (
                  <Empty>Katalogda ekipman yok. Yeni veri gelene kadar ölçüm gösterilmez.</Empty>
                )}
              </section>
              <section className="card">
                <div className="section-heading">
                  <div>
                    <p className="eyebrow">KAYITLI İNCELEMELER</p>
                    <h2>Son olaylar</h2>
                    <small className="muted">
                      Son {data.incidents.items.length} olay · {open} açık veya inceleniyor ·{' '}
                      {closed} kapalı
                    </small>
                  </div>
                  <a href="#/incidents">Tümünü aç ↗</a>
                </div>
                {data.incidents.items.length ? (
                  <div className="recent-events">
                    {data.incidents.items.slice(0, 5).map((incident) => (
                      <a key={incident.incident_id} href={`#/incidents/${incident.incident_id}`}>
                        <span>
                          <strong>
                            {likelyCause(
                              incident.latest_analysis_status === 'blocked'
                                ? 'blocked'
                                : incident.latest_report_status,
                              incident.latest_fault_code,
                              incident.latest_capacity_limit,
                              incident.latest_observation_codes,
                            )}
                          </strong>
                          <small>
                            {incident.asset_id} ·{' '}
                            <span className="mono">{incident.incident_id}</span>
                          </small>
                        </span>
                        <Badge
                          value={
                            incident.latest_report_status
                              ? reportState(
                                  incident.latest_report_status,
                                  incident.latest_observation_codes,
                                )
                              : incident.latest_analysis_status
                          }
                        />
                      </a>
                    ))}
                  </div>
                ) : (
                  <Empty>
                    Henüz olay kaydı yok. İlk analizi “Yeni deney başlat” ile çalıştırın.
                  </Empty>
                )}
              </section>
            </div>
          </>
        )
      )}
    </div>
  );
}
