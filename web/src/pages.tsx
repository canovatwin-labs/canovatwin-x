import { useCallback, useEffect, useRef, useState, type FormEvent } from 'react';
import type { ApiClient } from './api/client';
import type { Schema } from './api/types';
import type { Session } from './App';
import { Badge, Empty, ErrorNotice, Loading, PageHeading, Pager } from './components';
import { useLoad } from './hooks';
import { agentName, date, groups, likelyCause, outcomes, reportState, scenarios } from './labels';
import { ConditionsForm, ExperimentGuide, defaultConditions } from './Experiment';
import { AssetSelector, SiteSettings } from './Assets';
import { CsvUpload } from './CsvUpload';

/** Whether a listed incident's latest result needs someone to look (application 0.25.0). */
function needsLook(item: Schema['IncidentSummary']) {
  if (item.latest_analysis_status === 'blocked') return true;
  return (
    item.latest_report_status !== 'clear' &&
    reportState(item.latest_report_status, item.latest_observation_codes) !== 'partial_clear'
  );
}

export function IncidentList({ api }: { api: ApiClient }) {
  // The queue opens on incidents that wait for review; clear results are closed on creation.
  const [status, setStatus] = useState('pending');
  const [offset, setOffset] = useState(0);
  const [refresh, setRefresh] = useState(0);
  const { data, loading, error } = useLoad(
    () => api.incidents(status, offset),
    [api, status, offset, refresh],
  );
  return (
    <>
      <PageHeading
        kicker="İNCELEME MERKEZİ"
        title="Olay incelemeleri"
        action={
          <a className="button primary" href="#/new">
            + Yeni analiz
          </a>
        }
      >
        Kaydedilen analizleri ve inceleme durumlarını izleyin.
      </PageHeading>
      <section className="card">
        <div className="section-heading">
          <div>
            <h2>İnceleme kuyruğu</h2>
            <p className="muted">İnceleme durumu ile analiz sonucu ayrı gösterilir.</p>
            {data && !loading && error === undefined && (
              <small className="muted queue-counts">
                Bu sayfada {data.items.length} olay ·{' '}
                {data.items.filter((i) => i.status !== 'closed').length} inceleme bekliyor ·{' '}
                {data.items.filter(needsLook).length} dikkat gerektiriyor
              </small>
            )}
          </div>
          <div className="actions">
            <label className="inline-label">
              Durum filtresi
              <select
                value={status}
                onChange={(event) => {
                  setStatus(event.target.value);
                  setOffset(0);
                }}
              >
                <option value="pending">İnceleme bekleyenler (açık ve inceleniyor)</option>
                <option value="">Tüm durumlar</option>
                <option value="open">Açık</option>
                <option value="investigating">İnceleniyor</option>
                <option value="closed">Kapalı</option>
              </select>
            </label>
            <button
              className="secondary"
              onClick={() => setRefresh((value) => value + 1)}
              disabled={loading}
            >
              Yenile
            </button>
          </div>
        </div>
        {loading ? (
          <Loading />
        ) : error !== undefined ? (
          <ErrorNotice error={error} retry={() => setRefresh((value) => value + 1)} />
        ) : (
          data && (
            <>
              {data.items.length === 0 ? (
                <Empty>
                  {status === 'pending' && !offset
                    ? 'İnceleme bekleyen olay yok. Belirti bulunmayan sonuçlar otomatik kapatılır; ' +
                      'onları görmek için "Tüm durumlar"ı seçin.'
                    : `Bu sayfada olay yok. ${
                        offset
                          ? 'Önceki sayfaya dönebilirsiniz.'
                          : 'Yeni bir sentetik analiz başlatabilirsiniz.'
                      }`}
                </Empty>
              ) : (
                <div className="table-scroll">
                  <table>
                    <thead>
                      <tr>
                        <th>Olay / ekipman</th>
                        <th>İnceleme</th>
                        <th>Son rapor</th>
                        <th>Olası neden</th>
                        <th>Çalışma</th>
                        <th>Son güncelleme</th>
                        <th>
                          <span className="sr-only">Ayrıntı</span>
                        </th>
                      </tr>
                    </thead>
                    <tbody>
                      {data.items.map((item) => (
                        <tr key={item.incident_id}>
                          <td>
                            <a className="mono strong" href={`#/incidents/${item.incident_id}`}>
                              {item.incident_id}
                            </a>
                            <small>{item.asset_id}</small>
                            {item.latest_source_name && (
                              <small className="source-name" title={item.latest_source_name}>
                                Dosya: {item.latest_source_name}
                              </small>
                            )}
                          </td>
                          <td>
                            <Badge value={item.status} />
                            {item.auto_closed && (
                              <small className="muted">Otomatik · incelenecek bulgu yok</small>
                            )}
                          </td>
                          <td>
                            <Badge
                              value={
                                item.latest_analysis_status === 'blocked'
                                  ? 'blocked'
                                  : reportState(
                                      item.latest_report_status,
                                      item.latest_observation_codes,
                                    )
                              }
                            />
                          </td>
                          <td>
                            {likelyCause(
                              item.latest_analysis_status === 'blocked'
                                ? 'blocked'
                                : item.latest_report_status,
                              item.latest_fault_code,
                              item.latest_capacity_limit,
                              item.latest_observation_codes,
                            )}
                          </td>
                          <td>{item.run_count}</td>
                          <td>{date(item.updated_at)}</td>
                          <td>
                            <a className="text-link" href={`#/incidents/${item.incident_id}`}>
                              İncele →
                            </a>
                          </td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              )}
              <Pager
                name="Olaylar"
                offset={offset}
                count={data.items.length}
                onChange={setOffset}
              />
            </>
          )
        )}
      </section>
      <FeedbackCounts api={api} refresh={refresh} />
    </>
  );
}

/** Technician outcomes of closed incidents, counted from the audit trail. */
function FeedbackCounts({ api, refresh }: { api: ApiClient; refresh: number }) {
  const { data, error } = useLoad(() => api.feedback(), [api, refresh]);
  return (
    <section className="card feedback-counts" aria-labelledby="feedback-title">
      <h2 id="feedback-title">Teknisyen geri bildirimi</h2>
      <p className="muted">
        Bir kişinin kapattığı olaylarda kapanışta seçilen sonuç sayılır; yeniden açılan olay
        sayımdan çıkar. İncelenecek bulgu olmadığı için otomatik kapanan olaylar ayrı sayılır. Bu
        sayım analiz sonucunu değiştirmez.
      </p>
      {error !== undefined ? (
        <ErrorNotice error={error} />
      ) : data ? (
        <dl className="feedback-grid">
          <div>
            <dt>Kişinin kapattığı olay</dt>
            <dd>{data.closed}</dd>
          </div>
          {outcomes.map(([id, name]) => (
            <div key={id}>
              <dt>{name}</dt>
              <dd>{data[id]}</dd>
            </div>
          ))}
          <div>
            <dt>Geri bildirimsiz</dt>
            <dd>{data.without_feedback}</dd>
          </div>
          <div>
            <dt>Otomatik kapanan</dt>
            <dd>{data.auto_closed}</dd>
          </div>
        </dl>
      ) : (
        <Loading />
      )}
    </section>
  );
}

export function NewAnalysis({
  session,
  initialAsset,
}: {
  session: Session;
  initialAsset?: string;
}) {
  // Scenarios run on a synthetic unit; uploaded files go to a site asset (application
  // 0.25.0), so the two never share an asset. '' picks the first asset of each kind.
  const [assetId, setAssetId] = useState(initialAsset ?? '');
  const [assetReady, setAssetReady] = useState(false);
  const [uploadAssetId, setUploadAssetId] = useState(initialAsset ?? '');
  const [uploadReady, setUploadReady] = useState(false);
  const [uploadDefinition, setUploadDefinition] = useState<Schema['AssetDefinition']>();
  const selectUploadAsset = useCallback((asset: Schema['AssetDefinition']) => {
    setUploadAssetId(asset.asset_id);
    setUploadDefinition(asset);
  }, []);
  const [scenario, setScenario] = useState<Schema['ScenarioBody']['scenario']>('fan_loss');
  const [profile, setProfile] = useState<Schema['ScenarioBody']['profile']>('mvp12');
  const [count, setCount] = useState('360');
  const [dynamic, setDynamic] = useState(true);
  const [conditions, setConditions] = useState(defaultConditions);
  const [definition, setDefinition] = useState<Schema['AssetDefinition']>();
  const selectAsset = useCallback((asset: Schema['AssetDefinition']) => {
    setAssetId(asset.asset_id);
    setConditions(asset.default_conditions);
    setDefinition(asset);
  }, []);
  const [seed, setSeed] = useState('42');
  const [busy, setBusy] = useState(false);
  const lock = useRef(false);
  const mounted = useRef(true);
  useEffect(() => {
    mounted.current = true;
    return () => {
      mounted.current = false;
    };
  }, []);
  const [error, setError] = useState<unknown>();
  const writer = session.principal.role === 'writer';
  async function submit(event: FormEvent) {
    event.preventDefault();
    if (lock.current || !writer) return;
    const sampleCount = Number(count);
    const randomSeed = Number(seed);
    if (
      !count.trim() ||
      !seed.trim() ||
      !Number.isSafeInteger(sampleCount) ||
      sampleCount < 30 ||
      sampleCount > 600 ||
      !Number.isSafeInteger(randomSeed)
    ) {
      setError(new Error('Örnek sayısı 30–600 arasında, tohum ise güvenli bir tam sayı olmalı.'));
      return;
    }
    if (
      dynamic &&
      (!Number.isFinite(conditions.baseline_load_kw) ||
        conditions.baseline_load_kw < 2 ||
        conditions.baseline_load_kw > 8 ||
        !Number.isFinite(conditions.ambient_c) ||
        conditions.ambient_c < 18 ||
        conditions.ambient_c > 40 ||
        !Number.isFinite(conditions.fan_response_s) ||
        conditions.fan_response_s < 1 ||
        conditions.fan_response_s > 20)
    ) {
      setError(new Error('Çalışma koşullarını belirtilen aralıklarda doldurun.'));
      return;
    }
    if (!assetReady) return;
    lock.current = true;
    setBusy(true);
    setError(undefined);
    try {
      const record = await session.api.analyze({
        asset_id: assetId,
        scenario,
        profile,
        count: sampleCount,
        seed: randomSeed,
        ...(dynamic ? { conditions } : {}),
      });
      if (mounted.current) window.location.hash = `/incidents/${record.result.incident_id}`;
    } catch (issue) {
      if (mounted.current) setError(issue);
    } finally {
      lock.current = false;
      if (mounted.current) setBusy(false);
    }
  }
  return (
    <>
      <PageHeading kicker="ANALİZ" title="Yeni analiz">
        Tesisten dışa aktarılan bir CSV dosyasını yükleyin ya da sentetik bir senaryo çalıştırın.
        Yüklenen dosyalar saha ekipmanına, senaryolar sentetik üniteye kaydedilir; ikisi karışmaz.
      </PageHeading>
      {!writer && (
        <p className="notice warn">
          Salt okunur oturum. Analiz başlatmak için yazma yetkisiyle bağlanın.
        </p>
      )}
      <section className="card asset-picker" aria-labelledby="asset-picker-title">
        <h2 id="asset-picker-title">Ekipman ve analiz ayarları</h2>
        <p className="muted">
          Yüklenen dosya bu ekipmanın kimliğiyle ve analiz ayarlarıyla saklanır. Varsayılan,
          sentetik ünitelerden ayrı tutulan saha ekipmanıdır. Ekipman ve ayarları API
          yapılandırmasından gelir; panelden eklenemez.
        </p>
        <AssetSelector
          api={session.api}
          value={uploadAssetId}
          onSelect={selectUploadAsset}
          onReady={setUploadReady}
          disabled={!writer}
          source="site"
        />
        {uploadReady && uploadDefinition?.asset_id === uploadAssetId && (
          <SiteSettings definition={uploadDefinition} />
        )}
      </section>
      <CsvUpload
        session={session}
        assetId={uploadAssetId}
        assetReady={uploadReady}
        timezone={
          uploadDefinition?.asset_id === uploadAssetId ? uploadDefinition.timezone : undefined
        }
      />
      <div className="form-layout">
        <section className="card">
          <h2>Sentetik senaryo</h2>
          <p className="muted">Tek termal bölge · 1 sn örnekleme · Kayıtlı deney</p>
          {error !== undefined && <ErrorNotice error={error} />}
          <AssetSelector
            api={session.api}
            value={assetId}
            onSelect={selectAsset}
            onReady={setAssetReady}
            disabled={!writer || busy}
            source="synthetic"
            id="scenario-asset"
            title="Sentetik ünite"
          />
          {definition && (
            <p className="hint">
              Senaryolar yalnız sentetik ünitelerde çalışır; kayıt {definition.name} kimliğiyle
              yapılır.
            </p>
          )}
          <form onSubmit={submit}>
            <fieldset disabled={!writer || busy || !assetReady}>
              <label htmlFor="model">Simülasyon modeli</label>
              <select
                id="model"
                value={dynamic ? 'dynamic' : 'reference'}
                onChange={(e) => setDynamic(e.target.value === 'dynamic')}
              >
                <option value="dynamic">Dinamik işletim · Gecikme ve değişken yük</option>
                <option value="reference">Referans · Önceki sabit model</option>
              </select>
              <label htmlFor="scenario">Senaryo</label>
              <select
                id="scenario"
                value={scenario}
                onChange={(event) => setScenario(event.target.value as typeof scenario)}
              >
                {scenarios.map(([id, name]) => (
                  <option value={id} key={id}>
                    {name}
                  </option>
                ))}
              </select>
              <label htmlFor="profile">Uzman profili</label>
              <select
                id="profile"
                value={profile}
                onChange={(event) => setProfile(event.target.value as typeof profile)}
              >
                <option value="mvp12">mvp12 · 12 uygulanmış uzman</option>
                <option value="core6">core6 · İlk 6 uzman</option>
              </select>
              <p className="hint">
                Profildeki tüm uzmanlar her çalışmada çağrılmaz. Yürütülen adımlar rapordaki ajan
                izinde görünür.
              </p>
              <div className="form-row">
                <div>
                  <label htmlFor="count">Örnek sayısı</label>
                  <input
                    id="count"
                    type="number"
                    min="30"
                    max="600"
                    step="1"
                    required
                    value={count}
                    onChange={(event) => setCount(event.target.value)}
                  />
                </div>
                <div>
                  <label htmlFor="seed">Rastgelelik tohumu</label>
                  <input
                    id="seed"
                    type="number"
                    step="1"
                    required
                    value={seed}
                    onChange={(event) => setSeed(event.target.value)}
                  />
                </div>
              </div>
              {dynamic && <ConditionsForm value={conditions} onChange={setConditions} />}
              <button className="primary wide" disabled={!writer || busy || !assetReady}>
                {busy ? 'Analiz çalışıyor ve kaydediliyor…' : 'Analizi başlat ve kaydet'}
              </button>
            </fieldset>
          </form>
        </section>
        <ExperimentGuide
          scenario={scenario}
          count={Number(count)}
          dynamic={dynamic}
          conditions={conditions}
        />
      </div>
    </>
  );
}

export function AgentCatalog({ api }: { api: ApiClient }) {
  const [refresh, setRefresh] = useState(0);
  const { data, loading, error } = useLoad(() => api.agents(), [api, refresh]);
  const active = data?.filter((item) => item.status === 'active') ?? [];
  const planned = data?.filter((item) => item.status === 'planned') ?? [];
  return (
    <>
      <PageHeading kicker="UZMAN MİMARİSİ" title="Ajan kataloğu">
        Çalışan uzmanlar, görevleri ve kullanabildikleri araçlar.
      </PageHeading>
      {loading ? (
        <Loading />
      ) : error !== undefined ? (
        <ErrorNotice error={error} retry={() => setRefresh((value) => value + 1)} />
      ) : (
        data && (
          <>
            <div className="notice neutral">
              <b>{active.length} uzman çalışıyor.</b> Global Supervisor her analizde yalnızca
              gereken uzmanları sırayla çağırır; araç izinlerini, bütçeleri ve doğrulama kapılarını
              yönetir. LLM çağrısı yoktur.
            </div>
            {Object.entries(groups).map(([id, title]) => {
              const members = active.filter((item) => item.group === id);
              if (!members.length) return null;
              return (
                <section className="agent-group" key={id}>
                  <h2>
                    <span>{id}</span>
                    {title}
                  </h2>
                  <div className="agent-grid">
                    {members.map((agent) => (
                      <article className="agent-card active" key={agent.agent_id}>
                        <div className="section-heading">
                          <span className="mono">{agent.agent_id}</span>
                          <Badge value={agent.status} />
                        </div>
                        <h3>{agentName(agent.agent_id, agent.name)}</h3>
                        <p>{agent.purpose}</p>
                        {agent.allowed_tools.length > 0 && (
                          <details className="tech">
                            <summary>Teknik ayrıntı</summary>
                            <small>
                              İzinli araçlar:{' '}
                              <span className="mono">{agent.allowed_tools.join(', ')}</span>
                            </small>
                          </details>
                        )}
                      </article>
                    ))}
                  </div>
                </section>
              );
            })}
            {planned.length > 0 && (
              <p className="roadmap-line">
                <b>Yol haritası:</b> {planned.length} rol daha tanımlı fakat henüz uygulanmadı
                (bakım planlama, enerji analizi, PLC testleri, operatör asistanı gibi). Ayrıntılar{' '}
                <code>docs/ROADMAP.md</code> içinde.
              </p>
            )}
          </>
        )
      )}
    </>
  );
}
