import { useEffect, useRef, type ReactNode, type RefObject } from 'react';
import type { RecordAnalysis, Schema } from './api/types';
import { Badge, Stat } from './components';
import { ENERGY_ASSUMPTIONS, energySummary } from './energy';
import {
  capitalize,
  date,
  joinClauses,
  label,
  likelyCause,
  number,
  observationClauses,
  observationTitle,
  whatIfName,
} from './labels';
import { TelemetryChart, type ChartMarker } from './Telemetry';

type Hypothesis = NonNullable<RecordAnalysis['result']['report']>['hypotheses'][number];

function EvidenceLinks({ ids, onSelect }: { ids: string[]; onSelect?: (id: string) => void }) {
  return (
    <span className="evidence-links">
      {ids.length
        ? ids.map((id) =>
            onSelect ? (
              <button className="secondary" key={id} onClick={() => onSelect(id)}>
                {id}
              </button>
            ) : (
              <span key={id}>{id} </span>
            ),
          )
        : 'Yok'}
    </span>
  );
}

/**
 * A secondary report section: folded on screen so the first view stays short,
 * opened for printing so the PDF still carries every section.
 */
export function Fold({
  title,
  count,
  children,
}: {
  title: string;
  count?: number;
  children: ReactNode;
}) {
  return (
    <details className="report-fold print-open">
      <summary>
        <h3>{title}</h3>
        {count !== undefined && <span className="fold-count">{count}</span>}
      </summary>
      <div className="fold-body">{children}</div>
    </details>
  );
}

/** Classifier probability behind a candidate, read from its own supporting evidence. */
export function candidateProbability(record: RecordAnalysis, hypothesis: Hypothesis) {
  const supporting = new Set(hypothesis.supporting_evidence);
  const values = record.result.evidence
    .filter((item) => supporting.has(item.evidence_id) && item.metric.startsWith('signature_p_'))
    .map((item) => item.value);
  return values.length ? Math.max(...values) : undefined;
}

/** Estimated onset from A03, and the injected onset when the run came from the twin. */
export function chartMarkers(record: RecordAnalysis): ChartMarker[] {
  const samples = record.request.window.samples;
  const first = samples[0] ? Date.parse(samples[0].timestamp) : NaN;
  const markers: ChartMarker[] = [];
  const onset = record.result.evidence.find(
    (item) => item.producer === 'A03' && item.metric === 'change_onset_s',
  );
  if (onset && record.result.report?.status === 'needs_review')
    markers.push({ at: onset.value, label: 'Tahmini başlangıç', kind: 'detected' });
  const generation = record.generation ?? record.stream_experiment?.recipe.generation;
  if (generation && generation.scenario !== 'normal' && Number.isFinite(first)) {
    const injected = Date.parse(generation.start) + Math.floor(generation.count / 3) * 1000;
    markers.push({
      at: (injected - first) / 1000,
      label: 'Senaryo başlangıcı (sentetik)',
      kind: 'injected',
    });
  }
  return markers;
}

/** One plain Turkish sentence for "Ne oldu?", not a list of labels. */
export function whatHappened(record: RecordAnalysis) {
  const report = record.result.report!;
  if (report.status === 'clear') return 'Bu zaman penceresinde anormallik bulunmadı.';
  const clauses = [
    ...new Set(
      report.observations.map(
        (item) =>
          observationClauses[item.code] ?? observationTitle(item.code).toLocaleLowerCase('tr-TR'),
      ),
    ),
  ];
  if (report.status === 'insufficient_data')
    return clauses.length
      ? `Teşhis için veri yeterli değil: ${joinClauses(clauses)}.`
      : 'Teşhis için veri yeterli değil.';
  if (!clauses.length) return 'Ölçümler normal çalışmadan ayrıştı; ayrıntılar aşağıda.';
  const shown = clauses.slice(0, 3);
  const rest = clauses.length - shown.length;
  return `${capitalize(joinClauses(shown))}.${rest > 0 ? ` ${rest} gözlem daha aşağıda listelendi.` : ''}`;
}

/** Rounded model probabilities never read as certainty: 0.997 is "> %99", not "%100". */
export function probabilityText(probability: number) {
  if (probability >= 0.995) return '> %99';
  if (probability < 0.005) return '< %1';
  return `%${number(probability * 100, 0)}`;
}

/**
 * Display band for a classifier probability. The model was trained and scored on
 * simulation data only, so its number is not a field probability: the screen leads
 * with a band and keeps the number in a folded detail. Bands: ≥ 0,80 high,
 * 0,50–0,80 medium, below 0,50 low.
 */
export function confidenceLevel(probability: number) {
  if (probability >= 0.8) return 'Yüksek';
  if (probability >= 0.5) return 'Orta';
  return 'Düşük';
}

export const UNCALIBRATED =
  'kalibre edilmedi: yalnız simülasyonla eğitildi, sahadaki gerçek olasılık değildir';

/** The number behind a confidence band, folded, with the calibration caveat beside it. */
export function ConfidenceDetail({ probability }: { probability: number }) {
  return (
    <details className="print-open confidence-detail">
      <summary>Sayısal değer</summary>
      <small>
        Model olasılığı {probabilityText(probability)} · {UNCALIBRATED}.
      </small>
    </details>
  );
}

/** Title line that only the printed report shows. */
export function PrintHeader({ record }: { record: RecordAnalysis }) {
  const samples = record.request.window.samples;
  return (
    <header className="print-only print-header">
      <h1>CanovaTwin X · Arıza inceleme raporu</h1>
      <p>
        {record.request.window.asset_id} · {date(samples[0]!.timestamp)} —{' '}
        {date(samples.at(-1)!.timestamp)} · Motor {record.engine_version} · Çalışma {record.run_id}
      </p>
    </header>
  );
}

/**
 * The classifier explanation ends with "(model olasılığı > %99; simülasyon verisiyle
 * eğitilmiş model)". When the card already shows the confidence band and its folded
 * number, drop the number from the sentence; the training-data caveat stays.
 */
export function explanationText(explanation: string, probabilityShown: boolean) {
  return probabilityShown ? explanation.replace(/model olasılığı [^;()]+; /, '') : explanation;
}

/** One label for a candidate: the critique verdict and the assessment say the same thing. */
export function candidateStanding(
  assessment: Hypothesis['assessment'],
  verdict?: 'retained' | 'weak' | 'inconclusive',
) {
  if (verdict === 'weak') return { text: 'Zayıf aday', tone: 'warn' };
  if (verdict === 'inconclusive' || assessment === 'uncertain')
    return { text: 'Belirsiz aday', tone: 'warn' };
  if (verdict === 'retained') return { text: 'Desteklenen aday', tone: 'neutral' };
  return { text: 'Aday neden', tone: 'neutral' };
}

type HistoricalMatch = NonNullable<
  NonNullable<RecordAnalysis['result']['report']>['research']
>['historical_matches'][number];

/** Matches that read the same on screen become one row with a count, in first-seen order. */
export function groupMatches(matches: HistoricalMatch[]) {
  const groups = new Map<string, { similarity: string; candidates: string; runIds: string[] }>();
  for (const match of matches) {
    const similarity = `%${number(match.score * 100, 0)}`;
    const candidates = match.candidate_faults.map(label).join(', ') || 'Yok';
    const key = `${similarity}|${candidates}`;
    const group = groups.get(key) ?? { similarity, candidates, runIds: [] };
    group.runIds.push(match.run_id);
    groups.set(key, group);
  }
  return [...groups.values()];
}

/** Fan loss and fan command/feedback mismatch look alike in passive measurements. */
/** Printed pages include the notes that stay folded on screen. */
function usePrintOpen(container: RefObject<HTMLElement | null>) {
  useEffect(() => {
    const folded: HTMLDetailsElement[] = [];
    const open = () => {
      container.current
        ?.querySelectorAll<HTMLDetailsElement>('details.print-open')
        .forEach((item) => {
          if (!item.open) {
            item.open = true;
            folded.push(item);
          }
        });
    };
    const restore = () => {
      folded.splice(0).forEach((item) => (item.open = false));
    };
    window.addEventListener('beforeprint', open);
    window.addEventListener('afterprint', restore);
    return () => {
      window.removeEventListener('beforeprint', open);
      window.removeEventListener('afterprint', restore);
    };
  }, [container]);
}

const FAN_PAIR = new Set(['FAULT_F01', 'FAULT_F07']);
/** Same text as the engine's fan pair test (analysis/checks.py, FAN_PAIR_TEST). */
export const FAN_PAIR_TEST =
  'Fan arızalarını ayırmak için fan komutunu kısa süre değiştirin (örneğin %60 → %80): geri ' +
  'bildirim komutla orantılı değişiyorsa fan kapasite kaybı, sabit kalıyorsa sürücü/geri ' +
  'bildirim uyumsuzluğu daha olasıdır.';

/** Measured in the twin: scripts/experiments/fan_step_test.py, THESIS_CONCLUSION §2. */
export const FAN_STEP_RESULT =
  'Dijital ikizde komutu 60 sn boyunca 30 puan düşürmek iki arızayı tam şiddette 80/80 ayırdı. ' +
  'Yarı şiddette yalnız "değişti mi" diye bakmak 80 denemenin 40\'ında yanıldı; değişimin adımdan ' +
  'önceki geri bildirim/komut oranıyla orantılı olup olmadığına bakmak 80/80 ayırdı. İkizde geri ' +
  'bildirim gürültüsüzdür ve ayrım kısmen kurgu gereğidir; sahada doğrulanmadı.';

export function ResultBrief({
  record,
  onPrint = () => window.print(),
}: {
  record: RecordAnalysis;
  onPrint?: () => void;
}) {
  const report = record.result.report!;
  const [top, second] = report.hypotheses;
  const probability = top ? candidateProbability(record, top) : undefined;
  const onset = chartMarkers(record).find((marker) => marker.kind === 'detected');
  const first = record.request.window.samples[0];
  const fanPair = report.hypotheses.some((item) => FAN_PAIR.has(item.fault_code));
  // The pair test is shown in the fan note; the check list keeps the other checks.
  const checks = (report.next_checks ?? []).filter((check) => !fanPair || check !== FAN_PAIR_TEST);
  const capacity = report.observations.find((item) => item.code === 'COOLING_CAPACITY_LIMIT');
  const section = useRef<HTMLElement>(null);
  usePrintOpen(section);
  return (
    <section
      ref={section}
      className={`result-brief ${report.status}`}
      aria-labelledby="brief-title"
    >
      <div className="section-heading">
        <h2 id="brief-title">Özet</h2>
        <div className="actions">
          <Badge value={report.status} />
          <button className="secondary no-print" type="button" onClick={onPrint}>
            PDF olarak kaydet
          </button>
        </div>
      </div>
      <div className="brief-grid">
        <div>
          <h3>Ne oldu?</h3>
          <p>{whatHappened(record)}</p>
          {onset && first && (
            <small>
              Tahmini başlangıç:{' '}
              {date(new Date(Date.parse(first.timestamp) + onset.at * 1000).toISOString())}
            </small>
          )}
        </div>
        <div>
          <h3>Olası neden</h3>
          {top ? (
            <>
              <p>
                <strong>{label(top.fault_code)}</strong>
                {probability !== undefined && (
                  <> · {confidenceLevel(probability)} güven (simülasyonda eğitildi)</>
                )}
              </p>
              {probability !== undefined && <ConfidenceDetail probability={probability} />}
              {second && (
                <small>
                  İkinci aday: {label(second.fault_code)}
                  {candidateProbability(record, second) !== undefined &&
                    ` (${confidenceLevel(candidateProbability(record, second)!)} güven)`}
                </small>
              )}
            </>
          ) : report.status === 'needs_review' && capacity ? (
            <>
              <p>
                <strong>{likelyCause(report.status, null, true)}</strong> · arıza adayı değil
              </p>
              <small>{capacity.message.replace(/^[^:]*:\s*/, '')}</small>
            </>
          ) : (
            <p>
              {report.status === 'clear'
                ? 'Arıza adayı yok.'
                : report.status === 'insufficient_data'
                  ? 'Veri yetersiz: ölçümler fiziksel bir neden çıkarmaya yetmiyor.'
                  : 'Kanıtla desteklenen bir aday üretilemedi.'}
            </p>
          )}
          {fanPair && (
            <div className="pair-note" role="note">
              <p>
                <strong>Fan kaybı ile fan komutu/geri bildirim uyumsuzluğu karışabilir.</strong>{' '}
                Ayırt etmek için fan komutunu kısa süre değiştirip geri bildirimi izleyin.
              </p>
              <details className="print-open">
                <summary>Ayrıntı</summary>
                <p>
                  Pasif ölçümle sentetik testte bu iki arıza yaklaşık %81 doğrulukla ayrıldı; yüksek
                  güven kesinlik değildir. {FAN_PAIR_TEST} {FAN_STEP_RESULT}
                </p>
              </details>
            </div>
          )}
        </div>
        <div>
          <h3>Ne kontrol edilmeli?</h3>
          {checks.length ? (
            <ol>
              {checks.map((check) => (
                <li key={check}>{check}</li>
              ))}
            </ol>
          ) : (
            <p>
              {report.status === 'clear'
                ? 'Rutin izlemeye devam edin.'
                : 'Aday nedenlerin kanıtlarını inceleyin.'}
            </p>
          )}
        </div>
      </div>
      <small>{report.summary} Karar desteğidir; kesin fiziksel teşhis değildir.</small>
    </section>
  );
}

export function EnergyIndicator({ record }: { record: RecordAnalysis }) {
  const summary = energySummary(
    record.request.window.samples,
    record.request.research?.expected_interval_s ?? 1,
  );
  if (!summary) return null;
  const change =
    summary.earlyCoolingKw > 0
      ? ((summary.lateCoolingKw - summary.earlyCoolingKw) / summary.earlyCoolingKw) * 100
      : undefined;
  return (
    <Fold title="Enerji göstergesi">
      <div className="stats four">
        <Stat
          title="IT enerjisi"
          value={`${number(summary.itKwh, 3)} kWh`}
          detail={`${number(summary.hours * 60, 1)} dk pencere · ölçülen`}
        />
        <Stat
          title="Soğutma elektriği"
          value={`${number(summary.coolingKwh, 3)} kWh`}
          detail={`Tahmini · fan ${number(summary.fanKwh, 3)} + kompresör ${number(summary.compressorKwh, 3)}`}
        />
        <Stat
          title="Kısmi PUE (soğutma)"
          value={number(summary.partialPue, 2)}
          detail="(IT + soğutma elektriği) / IT"
        />
        <Stat
          title="Soğutma gücü değişimi"
          value={
            change === undefined
              ? '—'
              : `${change > 0 ? '+' : change < 0 ? '−' : ''}%${number(Math.abs(change), 0)}`
          }
          detail="Son üçte bir, ilk üçte bire göre"
        />
      </div>
      <p className="hint">
        Ölçülen değer yalnızca IT yüküdür. Fan gücü hızın küpüyle (
        {number(ENERGY_ASSUMPTIONS.ratedFanKw, 2)} kW anma), kompresör gücü çekilen ısı / COP{' '}
        {ENERGY_ASSUMPTIONS.cop} varsayımıyla tahmin edilir.
      </p>
    </Fold>
  );
}

function legacyModelNote(record: RecordAnalysis) {
  const generation = record.generation ?? record.stream_experiment?.recipe.generation;
  if (record.request.window.source !== 'synthetic') return undefined;
  if (!generation)
    return 'Bu kayıt referans üreticisiyle oluşturuldu: ölçüm modelle aynı denklemden geldiği için bu hata bağımsız bir doğrulama değildir.';
  if (generation.generator_version === 'dynamic-1.0')
    return 'Bu kayıt dynamic-1.0 ikiziyle oluşturuldu: tesis modelle birebir aynı olduğundan hata sıfıra yakındır ve bağımsız bir doğrulama değildir.';
  return undefined;
}

/** Which fault classes the window's measured channels can and cannot diagnose. */
export function CoverageFold({ coverage }: { coverage: Schema['ChannelCoverage'] }) {
  const diagnosable = coverage.classes.filter((item) => item.diagnosable);
  const blocked = coverage.classes.filter((item) => !item.diagnosable);
  return (
    <Fold title="Kanal kapsamı">
      <p>
        Bu pencerede {coverage.measured.length}/11 kanal ölçülüyor.
        {!coverage.physical_diagnosis &&
          ' Bu motor sürümü fiziksel teşhis için 11 kanalın hepsini ister; eksik kanal varken yalnız veri kalitesi sınıfları teşhis edilir.'}
      </p>
      <div className="coverage-grid">
        <div>
          <h4>Teşhis edilebilen arıza sınıfları</h4>
          <ul>
            {diagnosable.map((item) => (
              <li key={item.fault_code}>{label(item.fault_code)}</li>
            ))}
          </ul>
        </div>
        <div>
          <h4>Teşhis edilemeyen arıza sınıfları</h4>
          {blocked.length ? (
            <ul>
              {blocked.map((item) => (
                <li key={item.fault_code}>
                  {label(item.fault_code)}
                  <small>{item.reason}</small>
                </li>
              ))}
            </ul>
          ) : (
            <p className="muted">Yok.</p>
          )}
        </div>
      </div>
    </Fold>
  );
}

export function ReportView({
  record,
  onInspectEvidence,
  withBrief = true,
  coverage,
}: {
  record: RecordAnalysis;
  onInspectEvidence?: (id: string) => void;
  /** False when the page already shows the print header and the summary above its tabs. */
  withBrief?: boolean;
  /** Channel coverage of this run's window, when the page loaded it. */
  coverage?: Schema['ChannelCoverage'];
}) {
  const result = record.result;
  const report = result.report;
  const research = report?.research;
  const container = useRef<HTMLDivElement>(null);
  usePrintOpen(container);
  if (!report)
    return (
      <div className="notice danger" role="alert">
        <h2>Çalışma engellendi</h2>
        <p>Nihai rapor oluşturulmadı. Ajan izi ve hata nedenini inceleyin.</p>
        <p>
          <b>{result.failure?.code}</b> · {result.failure?.message}
        </p>
      </div>
    );
  const samples = record.request.window.samples;
  const reviews = new Map(
    (research?.hypothesis_reviews ?? []).map((review) => [review.fault_code, review]),
  );
  const shown = new Set(report.hypotheses.map((item) => item.fault_code));
  const eliminated = [...reviews.values()].filter((review) => !shown.has(review.fault_code));
  const modelNote = legacyModelNote(record);
  return (
    <div className="stack report" ref={container}>
      {withBrief && (
        <>
          <PrintHeader record={record} />
          <ResultBrief record={record} />
        </>
      )}
      <TelemetryChart
        samples={samples}
        interval={record.request.research?.expected_interval_s}
        markers={chartMarkers(record)}
      />
      <section>
        <h3>Neden adayları</h3>
        {report.hypotheses.length ? (
          <div className="hypotheses">
            {report.hypotheses.map((hypothesis, index) => {
              const probability = candidateProbability(record, hypothesis);
              const review = reviews.get(hypothesis.fault_code);
              const standing = candidateStanding(hypothesis.assessment, review?.verdict);
              return (
                <article key={hypothesis.fault_code}>
                  <div className="section-heading">
                    <h4>
                      {index + 1}. {label(hypothesis.fault_code)}
                    </h4>
                    <span className={`badge ${standing.tone}`}>{standing.text}</span>
                  </div>
                  {probability !== undefined && (
                    <div className="confidence">
                      <p>
                        Güven: <b>{confidenceLevel(probability)}</b>
                      </p>
                      <ConfidenceDetail probability={probability} />
                    </div>
                  )}
                  <p>{explanationText(hypothesis.explanation, probability !== undefined)}</p>
                  {review && <small>Eleştiri: {review.reason}</small>}
                  <details className="tech">
                    <summary>Kanıt kimlikleri</summary>
                    <small>
                      Destek:{' '}
                      <EvidenceLinks
                        ids={hypothesis.supporting_evidence}
                        onSelect={onInspectEvidence}
                      />
                    </small>
                    <small>
                      Karşı kanıt:{' '}
                      <EvidenceLinks
                        ids={hypothesis.contradicting_evidence ?? []}
                        onSelect={onInspectEvidence}
                      />
                    </small>
                  </details>
                </article>
              );
            })}
          </div>
        ) : (
          <p className="muted">
            {report.status === 'clear'
              ? 'Neden adayı yok.'
              : 'Nihai raporda neden adayı yok. Veri yetersizse bu, arıza olmadığı anlamına gelmez.'}
          </p>
        )}
        {eliminated.length > 0 && (
          <p className="muted eliminated">
            Eleştiri sonrası elenen:{' '}
            {eliminated
              .map((review) => `${label(review.fault_code)} (${label(review.verdict)})`)
              .join(', ')}
          </p>
        )}
      </section>
      {report.observations.length > 0 && (
        <Fold title="Gözlemler" count={report.observations.length}>
          <ul className="findings">
            {report.observations.map((observation) => (
              <li key={observation.code}>
                <b>{observationTitle(observation.code)}</b>
                <p>{observation.message}</p>
                <details className="tech">
                  <summary>Teknik ayrıntı</summary>
                  <small>
                    Kod <span className="mono">{observation.code}</span> · Kanıt:{' '}
                    <EvidenceLinks ids={observation.evidence_ids} onSelect={onInspectEvidence} />
                  </small>
                </details>
              </li>
            ))}
          </ul>
        </Fold>
      )}
      {coverage && <CoverageFold coverage={coverage} />}
      <EnergyIndicator record={record} />
      {research && (
        <>
          {research.model_mae_c != null && (
            <Fold title="Model değerlendirmesi">
              <div className="stats four">
                <Stat
                  title="MAE"
                  value={`${number(research.model_mae_c, 3)} °C`}
                  detail="Ortalama mutlak hata"
                />
                <Stat
                  title="RMSE"
                  value={`${number(research.model_rmse_c, 3)} °C`}
                  detail="Kök ortalama kare hata"
                />
                <Stat
                  title="Kıyas: sabit sıcaklık"
                  value={
                    research.model_persistence_rmse_c == null
                      ? '—'
                      : `${number(research.model_persistence_rmse_c, 3)} °C`
                  }
                  detail="Sıcaklık ilk değerinde kalsaydı RMSE"
                />
                <Stat
                  title="Model yeterliliği"
                  value={
                    modelNote ? 'Öz-tutarlılık' : research.model_adequate ? 'Uygun' : 'Sınırlı'
                  }
                  detail={
                    modelNote
                      ? 'Doğrulama değil: tesis modelle aynı denklemden'
                      : 'MAE ≤ 0,5 °C ve RMSE ≤ 0,75 °C'
                  }
                />
              </div>
              <p className="hint">
                Nominal parametreli tek bölge ısıl modeli, pencere boyunca açık çevrimde
                çalıştırılıp ölçülen referans sıcaklıkla karşılaştırılır.
                {!modelNote &&
                  ' Sentetik tesisin ısıl kütlesi, kayıp katsayısı ve sayaç hataları modelden farklıdır ve modele verilmez.'}{' '}
                Değerler saha doğruluğunu göstermez.
              </p>
              {modelNote && <p className="notice warn">{modelNote}</p>}
            </Fold>
          )}
          {research.simulation_cases && research.simulation_cases.length > 0 && (
            <Fold title="What-if hesapları" count={research.simulation_cases.length}>
              <p className="muted">
                Varsayımsal, açık çevrim hesapları. Fiziksel ekipmana uygulanmaz.
              </p>
              <div className="table-scroll">
                <table>
                  <thead>
                    <tr>
                      <th>Senaryo</th>
                      <th>Son sıcaklık</th>
                      <th>Temele göre azalma</th>
                    </tr>
                  </thead>
                  <tbody>
                    {research.simulation_cases.map((item) => (
                      <tr key={item.scenario_id}>
                        <td>{whatIfName(item.scenario_id)}</td>
                        <td>{number(item.final_c)} °C</td>
                        <td>{number(item.reduction_vs_baseline_c)} °C</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </Fold>
          )}
          {research.missing_fields && research.missing_fields.length > 0 && (
            <Fold title="Eksik veri analizi" count={research.missing_fields.length}>
              <ul>
                {research.missing_fields.map((field) => (
                  <li key={field.sensor}>
                    {field.sensor}: {field.missing_count} eksik ölçüm · en uzun boşluk{' '}
                    {number(field.longest_missing_s)} sn
                  </li>
                ))}
              </ul>
            </Fold>
          )}
          {research.document_hits && research.document_hits.length > 0 && (
            <Fold title="Doküman kaynakları" count={research.document_hits.length}>
              <p className="muted">Sözcük tabanlı arama · Kaydedilmiş sürüm</p>
              {research.document_hits.map((hit, index) => (
                <article className="source" key={`${hit.document_id}-${index}`}>
                  <h4>
                    {hit.title} <small>v{hit.version}</small>
                  </h4>
                  <blockquote>{hit.excerpt}</blockquote>
                  <details className="tech">
                    <summary>Teknik ayrıntı</summary>
                    <small>
                      {hit.document_id} · karakter {hit.start}–{hit.end}
                    </small>
                    <small className="mono">SHA-256: {hit.content_hash}</small>
                  </details>
                </article>
              ))}
            </Fold>
          )}
          {research.historical_matches && research.historical_matches.length > 0 && (
            <Fold title="Geçmiş eşleşmeleri" count={research.historical_matches.length}>
              <p className="muted">Belirti benzerliği, doğrulanmış teşhis değildir.</p>
              {groupMatches(research.historical_matches).map((group) => (
                <article className="review" key={group.runIds[0]}>
                  <p>
                    Belirti benzerliği: {group.similarity} · Geçmiş adaylar: {group.candidates}
                    {group.runIds.length > 1 && <> · {group.runIds.length} kayıt</>}
                  </p>
                  <details className="tech">
                    <summary>Teknik ayrıntı</summary>
                    {group.runIds.map((id) => (
                      <small className="mono" key={id}>
                        {id}
                      </small>
                    ))}
                  </details>
                </article>
              ))}
            </Fold>
          )}
        </>
      )}
      <details className="limitations print-open">
        <summary>Sınırlar ve inceleme notları ({report.limitations.length})</summary>
        <ul>
          {report.limitations.map((limitation, index) => (
            <li key={index}>{limitation}</li>
          ))}
        </ul>
      </details>
    </div>
  );
}

export { EvidenceView, TraceView } from './EvidenceExplorer';
