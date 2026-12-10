import { render, screen, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { describe, expect, it, vi } from 'vitest';
import type { RecordAnalysis } from '../src/api/types';

type Hypothesis = NonNullable<RecordAnalysis['result']['report']>['hypotheses'][number];
import { energySummary } from '../src/energy';
import {
  candidateStanding,
  chartMarkers,
  explanationText,
  FAN_PAIR_TEST,
  FAN_STEP_RESULT,
  groupMatches,
  probabilityText,
  confidenceLevel,
  fallbackCheck,
  FAN_CAP_NOTE,
  ReportView,
  ResultBrief,
  TraceView,
  uploadNote,
  whatHappened,
} from '../src/Report';
import { likelyCause, observationTitle } from '../src/labels';
import { seriesSegments, TemperatureChart } from '../src/Telemetry';
import { data } from './fixtures';
import partialFixture from './fixtures/partial.json';

/** Real engine 0.10.0 record: a 4-channel cooling-loss CSV (240 rows, last 180 analysed). */
const partial = partialFixture as unknown as RecordAnalysis;

/** Secondary sections are folded on screen; open one the way a reader would. */
async function openFold(title: string) {
  await userEvent.click(screen.getByRole('heading', { name: title }));
}

describe('scientific meaning and result states', () => {
  it('shows a blocked run as no final report', () => {
    render(<ReportView record={data.blocked} />);
    expect(screen.getByRole('alert')).toHaveTextContent('Çalışma engellendi');
    expect(screen.getByText('AGENT_BUDGET_EXCEEDED')).toBeVisible();
    expect(screen.queryByText('Özet')).not.toBeInTheDocument();
  });
  it('distinguishes insufficient data from a clear result', () => {
    render(<ReportView record={data.insufficient} />);
    expect(screen.getByText('Veri yetersiz')).toBeVisible();
    expect(screen.getByText('Eksik veri analizi')).toBeVisible();
    expect(screen.queryByText('Belirti yok')).not.toBeInTheDocument();
  });
  it('renders source text as text rather than executable HTML', () => {
    const record = structuredClone(data.record);
    record.result.report!.summary = '<img src=x onerror="window.pwned=1">';
    const { container } = render(<ReportView record={record} />);
    expect(screen.getByText(new RegExp(record.result.report!.summary.slice(0, 20)))).toBeVisible();
    expect(container.querySelector('img')).toBeNull();
  });
  it('supports legacy records with no research summary', () => {
    const record = structuredClone(data.record);
    record.result.report!.research = null;
    render(<ReportView record={record} />);
    expect(screen.getByText('Özet')).toBeVisible();
    expect(screen.queryByText('Model değerlendirmesi')).toBeNull();
  });
  it('shows actual execution count separately from catalog capacity', () => {
    render(<TraceView record={data.record} agents={data.agents} />);
    expect(screen.getByText(/11 adım kaydı/)).toHaveTextContent('0 LLM çağrısı · 0 fiziksel komut');
    expect(screen.getAllByRole('listitem')).toHaveLength(11);
  });
  it('separates a failed activation attempt from completed agent work', () => {
    render(<TraceView record={data.blocked} agents={data.agents} />);
    expect(screen.getByText(/2 adım kaydı/)).toHaveTextContent(
      '1 tamamlanan · 1 başarısız · 1 araç çağrısı',
    );
  });
  it('breaks the line at null values instead of converting them to zero', () => {
    const samples = structuredClone(data.record.request.window.samples.slice(0, 4));
    samples[1]!.inlet_c = null;
    const segments = seriesSegments(samples, 'inlet_c');
    expect(segments.map((segment) => segment.length)).toEqual([1, 2]);
    expect(segments.flat().map((point) => point.x)).toEqual([0, 2, 3]);
    expect(segments.flat().some((point) => point.y === 0)).toBe(false);
  });
  it('preserves real time gaps without drawing a continuous interpolation', () => {
    const samples = structuredClone(data.record.request.window.samples.slice(0, 3));
    samples[2]!.timestamp = new Date(Date.parse(samples[0]!.timestamp) + 10_000).toISOString();
    expect(
      seriesSegments(samples, 'inlet_c').map((segment) => segment.map((point) => point.x)),
    ).toEqual([[0, 1], [10]]);
  });
  it('uses an accessible empty state for absent temperatures', () => {
    const samples = structuredClone(data.record.request.window.samples.slice(0, 3));
    samples.forEach((sample) => {
      sample.inlet_c = null;
      sample.reference_inlet_c = null;
    });
    render(<TemperatureChart samples={samples} />);
    expect(screen.getByText('Gösterilebilecek sıcaklık ölçümü yok.')).toBeVisible();
    expect(screen.queryByRole('img')).toBeNull();
  });
});

function reviewed(): RecordAnalysis {
  const record = structuredClone(data.record);
  const report = record.result.report!;
  const probability = {
    ...record.result.evidence[0]!,
    producer: 'A03',
    evidence_id: 'EV-test-A03-signature_p_fan_mismatch',
    metric: 'signature_p_fan_mismatch',
    value: 0.83,
    unit: 'probability',
  };
  record.result.evidence.push(probability, {
    ...probability,
    evidence_id: 'EV-test-A03-change_onset_s',
    metric: 'change_onset_s',
    value: 40,
    unit: 's',
  });
  report.hypotheses[0]!.supporting_evidence.push(probability.evidence_id);
  report.next_checks = ['Fan komutunu kısa süre değiştirin.', 'Sürücü kablajını kontrol edin.'];
  return record;
}

describe('plain-language result brief', () => {
  it('answers what happened, the likely cause and what to check first', () => {
    render(<ReportView record={reviewed()} />);
    const brief = screen.getByRole('region', { name: 'Özet' });
    expect(within(brief).getByText('Ne oldu?')).toBeVisible();
    expect(within(brief).getByText('Fan komutu / geri bildirim uyumsuzluğu')).toBeVisible();
    // Fan mismatch leads with fan loss second: the band stops at "Orta" (buyer round 2, A2).
    expect(within(brief).getByText(/Orta güven \(simülasyonda eğitildi\)/)).toBeVisible();
    expect(within(brief).getByText(/İkinci aday: Fan performans kaybı/)).toBeVisible();
    expect(
      within(brief)
        .getAllByRole('listitem')
        .map((item) => item.textContent),
    ).toEqual(['Fan komutunu kısa süre değiştirin.', 'Sürücü kablajını kontrol edin.']);
    expect(within(brief).getByText(/Tahmini başlangıç/)).toBeVisible();
  });
  it('falls back gracefully on records written before next checks existed', () => {
    render(<ReportView record={data.record} />);
    expect(screen.getByText('Aday nedenlerin kanıtlarını inceleyin.')).toBeVisible();
  });
  it('merges the critique into each candidate and lists eliminated ones once', () => {
    render(<ReportView record={reviewed()} />);
    expect(screen.queryByText('Hipotez eleştirisi')).toBeNull();
    const cards = screen.getAllByRole('article').filter((item) => item.closest('.hypotheses'));
    // One label per candidate: "Sonuçsuz" (critique) and "Belirsiz aday" (assessment) merge.
    const labels = [...cards[0]!.querySelectorAll('.section-heading .badge')];
    expect(labels.map((item) => item.textContent)).toEqual(['Belirsiz aday']);
    expect(within(cards[0]!).queryByText('Sonuçsuz')).toBeNull();
    expect(cards[0]!.querySelector('.confidence b')).toHaveTextContent('Orta');
    expect(within(cards[0]!).getByText(/Model olasılığı %83/)).not.toBeVisible();
    expect(screen.getByText(/Eleştiri sonrası elenen: IT yükü artışı \(Zayıf\)/)).toBeVisible();
  });
  it('keeps evidence identifiers and hashes behind technical details', () => {
    const { container } = render(<ReportView record={reviewed()} />);
    const details = [...container.querySelectorAll('details.tech')];
    expect(details.length).toBeGreaterThan(0);
    expect(details.every((item) => !item.hasAttribute('open'))).toBe(true);
    for (const item of screen.getAllByText('EV-871dc9a79dd55507-A03-fan_error_pct'))
      expect(item).not.toBeVisible();
  });
  it('prints the report for PDF export', async () => {
    const print = vi.spyOn(window, 'print').mockImplementation(() => undefined);
    render(<ReportView record={reviewed()} />);
    await userEvent.click(screen.getByRole('button', { name: 'PDF olarak kaydet' }));
    expect(print).toHaveBeenCalledOnce();
  });
  it('opens folded notes while printing and folds them back afterwards', () => {
    const { container } = render(<ReportView record={reviewed()} />);
    const notes = container.querySelector<HTMLDetailsElement>('details.limitations')!;
    window.dispatchEvent(new Event('beforeprint'));
    expect(notes.open).toBe(true);
    window.dispatchEvent(new Event('afterprint'));
    expect(notes.open).toBe(false);
  });
  it('says when the model error is not an independent check', async () => {
    render(<ReportView record={data.record} />);
    await openFold('Model değerlendirmesi');
    expect(screen.getByText(/referans üreticisiyle oluşturuldu/)).toBeVisible();
    expect(screen.getByText('Öz-tutarlılık')).toBeVisible();
    expect(screen.queryByText('Uygun')).toBeNull();
    expect(screen.queryByText(/modelden farklıdır/)).toBeNull();
    expect(screen.getByText('Kıyas: sabit sıcaklık')).toBeVisible();
  });
});

describe('what happened, in one sentence', () => {
  function withObservations(status: 'needs_review' | 'insufficient_data', codes: string[]) {
    const record = structuredClone(data.record);
    const report = record.result.report!;
    report.status = status;
    report.observations = codes.map((code) => ({ code, message: 'x', evidence_ids: [] }));
    return record;
  }
  it('joins findings into a Turkish sentence instead of listing labels', () => {
    expect(
      whatHappened(withObservations('needs_review', ['TEMPERATURE_RISE', 'FAN_TRACKING'])),
    ).toBe('Sıcaklık pencere boyunca yükseldi ve fan geri bildirimi komutu izlemedi.');
    expect(
      whatHappened(
        withObservations('needs_review', [
          'HIGH_TEMPERATURE',
          'FAN_TRACKING',
          'LOW_AIRFLOW',
          'LOW_COOLING',
        ]),
      ),
    ).toBe(
      'Giriş sıcaklığı eşiğin üzerine çıktı, fan geri bildirimi komutu izlemedi ve hava debisi fan hızına göre düşük kaldı. 1 gözlem daha aşağıda listelendi.',
    );
  });
  it('says why the data is not enough when it abstains', () => {
    expect(
      whatHappened(
        withObservations('insufficient_data', ['QUALITY_MISSING_VALUES', 'QUALITY_LATEST_AGE_S']),
      ),
    ).toBe(
      'Teşhis için veri yeterli değil: bazı sensör ölçümleri eksik ve son ölçüm güncel değil.',
    );
    expect(whatHappened(withObservations('insufficient_data', []))).toBe(
      'Teşhis için veri yeterli değil.',
    );
  });
  it('names the engine 0.12.0 findings in the same sentence (system audit)', () => {
    expect(
      whatHappened(
        withObservations('insufficient_data', [
          'CALM_WINDOW_TOO_SHORT',
          'QUALITY_UNMEASURED_CHANNELS',
        ]),
      ),
    ).toBe(
      'Teşhis için veri yeterli değil: pencere "belirti yok" demek için çok kısa ve kaynak bazı kanalları hiç ölçmüyor.',
    );
    expect(
      whatHappened(
        withObservations('insufficient_data', [
          'QUALITY_UNMEASURED_CHANNELS',
          'QUALITY_INLET_CONSTANT_S',
        ]),
      ),
    ).toBe(
      'Teşhis için veri yeterli değil: kaynak bazı kanalları hiç ölçmüyor ve giriş sıcaklığı pencere boyunca tek bir değer gösteriyor.',
    );
    expect(observationTitle('CALM_WINDOW_TOO_SHORT')).toBe('Pencere çok kısa');
    expect(
      whatHappened(
        withObservations('insufficient_data', [
          'CALM_WINDOW_TOO_LONG',
          'QUALITY_UNMEASURED_CHANNELS',
        ]),
      ),
    ).toBe(
      'Teşhis için veri yeterli değil: pencere "belirti yok" demek için çok uzun ve kaynak bazı kanalları hiç ölçmüyor.',
    );
    expect(observationTitle('CALM_WINDOW_TOO_LONG')).toBe('Pencere çok uzun');
    expect(observationTitle('QUALITY_INLET_CONSTANT_S')).toBe('Giriş sıcaklığı hiç değişmiyor');
    expect(observationTitle('MEASURED_LOW_TEMPERATURE')).toBe('Ölçülen kanallarda düşük sıcaklık');
    expect(observationTitle('MEASURED_LOW_AIR_DELTA')).toBe('Dönüş ile besleme arasında fark yok');
    expect(likelyCause('needs_review', null, false, ['MEASURED_LOW_AIR_DELTA'])).toBe(
      'Neden belirlenemedi (kısmi kapsam)',
    );
    expect(likelyCause('insufficient_data', null, false, ['CALM_WINDOW_TOO_SHORT'])).toBe(
      'Veri yetersiz',
    );
  });
});

describe('short first view', () => {
  it('shows only the summary, the temperature chart and the candidates unfolded', () => {
    const { container } = render(<ReportView record={reviewed()} />);
    expect(screen.getByRole('region', { name: 'Özet' })).toBeVisible();
    expect(screen.getByRole('img', { name: /giriş ve referans sıcaklığı/ })).toBeVisible();
    expect(screen.getByRole('heading', { name: 'Neden adayları' })).toBeVisible();
    const folds = [...container.querySelectorAll<HTMLDetailsElement>('details.report-fold')];
    expect(folds.map((fold) => fold.querySelector('h3')!.textContent)).toEqual(
      expect.arrayContaining([
        'Gözlemler',
        'Enerji göstergesi',
        'Model değerlendirmesi',
        'What-if hesapları',
        'Doküman kaynakları',
      ]),
    );
    expect(folds.every((fold) => !fold.open)).toBe(true);
    expect(screen.getByText(/COP 3/)).not.toBeVisible();
  });
  it('opens every folded section for the PDF and folds them back afterwards', () => {
    const { container } = render(<ReportView record={reviewed()} />);
    const folds = [...container.querySelectorAll<HTMLDetailsElement>('details.report-fold')];
    expect(folds.length).toBeGreaterThanOrEqual(5);
    window.dispatchEvent(new Event('beforeprint'));
    expect(folds.every((fold) => fold.open)).toBe(true);
    expect(screen.getByText(/COP 3/)).toBeVisible();
    window.dispatchEvent(new Event('afterprint'));
    expect(folds.every((fold) => !fold.open)).toBe(true);
  });
});

describe('onset markers', () => {
  it('marks the estimated change only for reviewed faults', () => {
    const record = reviewed();
    expect(chartMarkers(record)).toEqual([
      { at: 40, label: 'Tahmini başlangıç', kind: 'detected' },
    ]);
    record.result.report!.status = 'clear';
    expect(chartMarkers(record)).toEqual([]);
  });
  it('adds the injected onset for twin runs and draws both lines', () => {
    const record = reviewed();
    record.generation = {
      generator_version: 'dynamic-1.1',
      scenario: 'fan_mismatch',
      count: 120,
      seed: 42,
      start: record.request.window.samples[0]!.timestamp,
      conditions: { workload: 'cyclic', baseline_load_kw: 4.2, ambient_c: 30, fan_response_s: 6 },
      asset_id: 'synthetic-unit-01',
    };
    expect(chartMarkers(record).map((marker) => [marker.kind, marker.at])).toEqual([
      ['detected', 40],
      ['injected', 40],
    ]);
    const { container } = render(<ReportView record={record} />);
    expect(container.querySelectorAll('.chart-marker.detected line')).toHaveLength(1);
    expect(container.querySelectorAll('.chart-marker.injected line')).toHaveLength(1);
    expect(screen.queryByText(/referans üreticisiyle/)).toBeNull();
  });
  it('judges model adequacy only when the twin differs from the model', async () => {
    const record = reviewed();
    record.generation = {
      generator_version: 'dynamic-1.1',
      scenario: 'fan_loss',
      count: 120,
      seed: 42,
      start: record.request.window.samples[0]!.timestamp,
      conditions: { workload: 'steady', baseline_load_kw: 4.2, ambient_c: 30, fan_response_s: 6 },
      asset_id: 'synthetic-unit-01',
    };
    render(<ReportView record={record} />);
    await openFold('Model değerlendirmesi');
    expect(screen.queryByText('Öz-tutarlılık')).toBeNull();
    expect(screen.getByText(/modelden farklıdır ve modele verilmez/)).toBeVisible();
  });
});

describe('energy indicator', () => {
  const sample = (second: number, it: number, cooling: number, fan: number) => ({
    ...data.record.request.window.samples[0]!,
    timestamp: new Date(Date.UTC(2026, 0, 1, 0, 0, second)).toISOString(),
    it_load_kw: it,
    cooling_kw: cooling,
    fan_feedback_pct: fan,
  });
  it('integrates measured IT power and estimated cooling electricity', () => {
    const summary = energySummary([sample(0, 4, 6, 50), sample(1, 4, 6, 50), sample(2, 4, 6, 50)])!;
    expect(summary.itKwh).toBeCloseTo((4 * 2) / 3600, 9);
    expect(summary.fanKwh).toBeCloseTo((0.75 * 0.125 * 2) / 3600, 9);
    expect(summary.compressorKwh).toBeCloseTo((2 * 2) / 3600, 9);
    expect(summary.partialPue).toBeCloseTo((4 + 0.09375 + 2) / 4, 9);
  });
  it('skips gaps and missing values instead of inventing energy', () => {
    const missing = { ...sample(1, 4, 6, 50), cooling_kw: null };
    const summary = energySummary([
      sample(0, 4, 6, 50),
      missing,
      sample(30, 4, 6, 50),
      sample(31, 4, 6, 50),
    ])!;
    expect(summary.hours * 3600).toBe(1);
    expect(energySummary([sample(0, 4, 6, 50)])).toBeUndefined();
  });
  it('shows the indicator with its assumptions', async () => {
    render(<ReportView record={data.record} />);
    expect(screen.getByText('Enerji göstergesi')).toBeVisible();
    await openFold('Enerji göstergesi');
    expect(screen.getByText(/COP 3/)).toBeVisible();
    expect(screen.getByText(/0,75 kW anma/)).toBeVisible();
  });
  it('writes a falling cooling trend with a Turkish minus sign', async () => {
    const samples = Array.from({ length: 9 }, (_, i) => sample(i, 4, i < 3 ? 8 : 6, 50));
    const record = {
      ...data.record,
      request: { ...data.record.request, window: { ...data.record.request.window, samples } },
    };
    render(<ReportView record={record} />);
    await openFold('Enerji göstergesi');
    expect(screen.getByText(/^−%\d+$/)).toBeVisible();
    expect(screen.queryByText(/%-/)).toBeNull();
  });
});

describe('candidate card says each thing once', () => {
  it('maps critique verdict and assessment to a single label', () => {
    expect(candidateStanding('candidate', 'retained')).toEqual({
      text: 'Desteklenen aday',
      tone: 'neutral',
    });
    expect(candidateStanding('uncertain', 'inconclusive').text).toBe('Belirsiz aday');
    expect(candidateStanding('candidate', 'weak').text).toBe('Zayıf aday');
    expect(candidateStanding('uncertain').text).toBe('Belirsiz aday');
    expect(candidateStanding('candidate').text).toBe('Aday neden');
  });
  it('leads with a confidence band and folds the number with the calibration note', async () => {
    const record = reviewed();
    const top = record.result.report!.hypotheses[0]!;
    top.explanation =
      'Fan komutu ile geri bildirim ayrışıyor (model olasılığı > %99; simülasyon verisiyle eğitilmiş model).';
    const evidence = record.result.evidence.find(
      (item) => item.metric === 'signature_p_fan_mismatch',
    )!;
    evidence.value = 0.997;
    record.result.report!.research!.hypothesis_reviews![0]!.verdict = 'retained';
    top.assessment = 'candidate';
    render(<ReportView record={record} />);
    const card = screen
      .getAllByRole('article')
      .find((item) => item.closest('.hypotheses') && item.textContent?.includes('1.'))!;
    expect(card.textContent!.match(/> %99/g)).toHaveLength(1);
    expect(within(card).queryByRole('meter')).toBeNull();
    expect(within(card).getByText('Orta')).toBeVisible();
    const number = within(card).getByText(/Model olasılığı > %99/);
    expect(number).not.toBeVisible();
    expect(number).toHaveTextContent('kalibre edilmedi');
    expect(number).toHaveTextContent(FAN_CAP_NOTE);
    await userEvent.click(within(card).getByText('Sayısal değer'));
    expect(number).toBeVisible();
    expect(
      within(card).getByText(
        'Fan komutu ile geri bildirim ayrışıyor (simülasyon verisiyle eğitilmiş model).',
      ),
    ).toBeVisible();
    expect(within(card).getByText('Desteklenen aday')).toBeVisible();
    expect(within(card).queryByText('Korundu')).toBeNull();
    expect(within(card).queryByText('Aday neden')).toBeNull();
  });
  it('keeps the sentence whole when there is no bar to carry the number', () => {
    const text = 'X (model olasılığı %42,0; simülasyon verisiyle eğitilmiş model).';
    expect(explanationText(text, false)).toBe(text);
    expect(explanationText(text, true)).toBe('X (simülasyon verisiyle eğitilmiş model).');
  });
});

describe('probability text', () => {
  it('never rounds a model probability up to certainty', () => {
    expect(probabilityText(0.997)).toBe('> %99');
    expect(probabilityText(0.42)).toBe('%42');
    expect(probabilityText(0.001)).toBe('< %1');
  });
  it('shows a band, not a number, wherever a reader looks first', () => {
    expect(confidenceLevel(0.997)).toBe('Yüksek');
    expect(confidenceLevel(0.8)).toBe('Yüksek');
    expect(confidenceLevel(0.79)).toBe('Orta');
    expect(confidenceLevel(0.5)).toBe('Orta');
    expect(confidenceLevel(0.49)).toBe('Düşük');
    const record = reviewed();
    record.result.evidence.find((item) => item.metric === 'signature_p_fan_mismatch')!.value =
      0.997;
    const second = { ...record.result.evidence.at(-2)!, evidence_id: 'EV-test-A03-p-loss' };
    record.result.evidence.push({ ...second, metric: 'signature_p_fan_loss', value: 0.62 });
    record.result.report!.hypotheses[1]!.supporting_evidence.push(second.evidence_id);
    render(<ResultBrief record={record} />);
    const brief = screen.getByRole('region', { name: 'Özet' });
    const lead = within(brief).getByText(/Orta güven \(simülasyonda/);
    expect(lead.closest('p')!.textContent).not.toMatch(/%/);
    expect(within(brief).getByText(/İkinci aday: Fan performans kaybı/).textContent).toMatch(
      /\(Orta güven\)$/,
    );
    const folded = within(brief).getByText(/Model olasılığı > %99/);
    expect(folded).not.toBeVisible();
    expect(folded).toHaveTextContent('kalibre edilmedi');
  });
});

describe('engine 0.7.0 findings in the summary', () => {
  it('warns in two short sentences and folds the detail', async () => {
    const record = reviewed();
    record.result.report!.next_checks = [FAN_PAIR_TEST, 'Sürücü kablajını kontrol edin.'];
    render(<ReportView record={record} />);
    const brief = screen.getByRole('region', { name: 'Özet' });
    const note = within(brief).getByRole('note');
    expect(note.querySelector('p')).toHaveTextContent(
      /^Fan kaybı ile fan komutu\/geri bildirim uyumsuzluğu karışabilir\. Ayırt etmek için fan komutunu kısa süre değiştirip geri bildirimi izleyin\.$/,
    );
    const detail = within(note).getByText(/yaklaşık %81/);
    expect(detail).not.toBeVisible();
    await userEvent.click(within(note).getByText('Ayrıntı'));
    expect(detail).toBeVisible();
    expect(detail).toHaveTextContent('yüksek güven kesinlik değildir');
    expect(detail).toHaveTextContent(FAN_PAIR_TEST);
    // The step test was measured in the twin; the note gives the result and its limits.
    expect(detail).toHaveTextContent(FAN_STEP_RESULT);
    expect(detail).toHaveTextContent('tam şiddette 80/80');
    expect(detail).toHaveTextContent("80 denemenin 40'ında yanıldı");
    expect(detail).toHaveTextContent('sahada doğrulanmadı');
    // The pair test is in the note, so the check list does not repeat it.
    expect(
      within(brief)
        .getAllByRole('listitem')
        .map((item) => item.textContent),
    ).toEqual(['Sürücü kablajını kontrol edin.']);
  });
  it('prints the folded fan detail even when the summary sits outside the report', () => {
    render(<ResultBrief record={reviewed()} />);
    const details = screen.getByRole('note').querySelector('details')!;
    expect(details.open).toBe(false);
    window.dispatchEvent(new Event('beforeprint'));
    expect(details.open).toBe(true);
    window.dispatchEvent(new Event('afterprint'));
    expect(details.open).toBe(false);
  });
  it('gives the note when only one fan candidate is listed', () => {
    const record = reviewed();
    const report = record.result.report!;
    report.hypotheses = report.hypotheses.filter((item) => item.fault_code === 'FAULT_F07');
    report.next_checks = ['Sürücü kablajını kontrol edin.'];
    render(<ReportView record={record} />);
    expect(screen.getByRole('note')).toHaveTextContent(FAN_PAIR_TEST);
  });
  it('shows no fan note for other causes', () => {
    const record = reviewed();
    const report = record.result.report!;
    report.hypotheses = report.hypotheses.map((item) => ({ ...item, fault_code: 'FAULT_F02' }));
    report.hypotheses.length = 1;
    render(<ReportView record={record} />);
    expect(screen.queryByRole('note')).toBeNull();
  });
  it('names a cooling unit near its capacity instead of "no candidate"', () => {
    const record = reviewed();
    const report = record.result.report!;
    report.hypotheses = [];
    report.observations = [
      { ...report.observations[0]!, code: 'TEMPERATURE_RISE' },
      {
        ...report.observations[0]!,
        code: 'COOLING_CAPACITY_LIMIT',
        message:
          'Soğutma kapasitesi sınırda: son bölümde BT yükünün anma soğutma kapasitesine oranı %78. Isınma, yükün kapasiteye yaklaşmasından kaynaklanabilir.',
      },
    ];
    report.next_checks = ['BT yükünü soğutma ünitesinin anma kapasitesiyle karşılaştırın.'];
    render(<ReportView record={record} />);
    const brief = screen.getByRole('region', { name: 'Özet' });
    expect(within(brief).getByText('Soğutma kapasitesi sınırda')).toBeVisible();
    expect(within(brief).getByText(/arıza adayı değil/)).toBeVisible();
    expect(within(brief).getByText(/^son bölümde BT yükünün .* oranı %78\./)).toBeVisible();
    expect(within(brief).queryByText('Kanıtla desteklenen bir aday üretilemedi.')).toBeNull();
    expect(whatHappened(record)).toBe(
      'Sıcaklık pencere boyunca yükseldi ve BT yükü soğutma kapasitesinin sınırına yaklaştı.',
    );
  });
  it('says the data are insufficient when a sensor stopped changing', () => {
    const record = structuredClone(data.insufficient);
    const report = record.result.report!;
    report.hypotheses = [];
    report.observations = [{ ...report.observations[0]!, code: 'QUALITY_INLET_UNCHANGED_S' }];
    render(<ReportView record={record} />);
    const brief = screen.getByRole('region', { name: 'Özet' });
    expect(within(brief).getByText(/^Veri yetersiz: /)).toBeVisible();
    expect(whatHappened(record)).toBe(
      'Teşhis için veri yeterli değil: giriş sıcaklık sensörü uzun süre aynı değeri gösteriyor.',
    );
  });
  it('merges historical matches that read the same and counts them', async () => {
    const record = reviewed();
    const research = record.result.report!.research!;
    const [match] = research.historical_matches;
    research.historical_matches = [
      match!,
      { ...match!, run_id: 'RUN-second' },
      { ...match!, run_id: 'RUN-third', score: 0.5 },
    ];
    expect(groupMatches(research.historical_matches).map((group) => group.runIds)).toEqual([
      [match!.run_id, 'RUN-second'],
      ['RUN-third'],
    ]);
    render(<ReportView record={record} />);
    await openFold('Geçmiş eşleşmeleri');
    const rows = screen.getAllByText(/^Belirti benzerliği:/);
    expect(rows.map((row) => row.textContent)).toEqual([
      'Belirti benzerliği: %100 · Geçmiş adaylar: Fan komutu / geri bildirim uyumsuzluğu, Fan performans kaybı · 2 kayıt',
      'Belirti benzerliği: %50 · Geçmiş adaylar: Fan komutu / geri bildirim uyumsuzluğu, Fan performans kaybı',
    ]);
  });
});

describe('plain summary wording', () => {
  it('names missing measurements once, not as two findings', () => {
    const record = structuredClone(data.record);
    const report = record.result.report!;
    report.status = 'insufficient_data';
    report.observations = [
      { code: 'QUALITY_MISSING_VALUES', message: 'Eksik sensör ölçümü var.', evidence_ids: [] },
      { code: 'MISSING_SENSOR_VALUES', message: 'Eksik değer var.', evidence_ids: [] },
    ];
    expect(whatHappened(record)).toBe(
      'Teşhis için veri yeterli değil: bazı sensör ölçümleri eksik.',
    );
  });
});

describe('channel coverage section', () => {
  const classes = [
    ['FAULT_F01', false, 'Kuralın okuduğu kanal ölçülmüyor: fan geri bildirimi.'],
    [
      'FAULT_F03',
      true,
      'Veri kalitesinden ve zaman damgalarından çıkarılır; belirli bir kanal gerektirmez.',
    ],
    [
      'FAULT_F07',
      false,
      'Kuralın kanalları ölçülüyor, ama bu motor sürümü fiziksel teşhis için 11 kanalın hepsini istiyor; eksik: IT yükü.',
    ],
    [
      'FAULT_F08',
      true,
      'Veri kalitesinden ve zaman damgalarından çıkarılır; belirli bir kanal gerektirmez.',
    ],
  ] as const;
  const coverage = {
    schema_version: '1.0' as const,
    measured: ['inlet_c', 'supply_c', 'return_c', 'ambient_c', 'fan_command_pct'],
    declared_unmeasured: ['fan_feedback_pct', 'it_load_kw'],
    without_values: [],
    physical_diagnosis: false,
    classes: classes.map(([fault_code, diagnosable, reason]) => ({
      fault_code,
      label: '',
      diagnosable,
      required: [],
      missing: [],
      reason,
    })),
  };
  it('lists what the measured channels can and cannot diagnose, folded and printed', async () => {
    render(<ReportView record={data.record} coverage={coverage} />);
    expect(screen.queryByText('Teşhis edilebilen arıza sınıfları')).not.toBeVisible();
    await openFold('Kanal kapsamı');
    expect(screen.getByText(/Bu pencerede 5\/11 kanal ölçülüyor\./)).toBeVisible();
    const can = screen.getByRole('heading', {
      name: 'Teşhis edilebilen arıza sınıfları',
    }).parentElement!;
    expect(
      within(can)
        .getAllByRole('listitem')
        .map((item) => item.textContent),
    ).toEqual(['Eksik sensör verisi', 'Haberleşme kaybı']);
    const cannot = screen.getByRole('heading', {
      name: 'Teşhis edilemeyen arıza sınıfları',
    }).parentElement!;
    expect(within(cannot).getAllByRole('listitem')[1]).toHaveTextContent(
      'Fan komutu / geri bildirim uyumsuzluğu' + classes[2][2],
    );
    expect(screen.getByText('Kanal kapsamı').closest('details')).toHaveClass('print-open');
  });
  it('is left out when the page did not load it', () => {
    render(<ReportView record={data.record} />);
    expect(screen.queryByText('Kanal kapsamı')).toBeNull();
  });
});

/** The reviewed record with its two candidates replaced, the top one at the given probability. */
function leading(top: string, second: string, probability = 0.9) {
  const record = reviewed();
  const [first, next] = record.result.report!.hypotheses as [Hypothesis, Hypothesis];
  first.fault_code = top as Hypothesis['fault_code'];
  next.fault_code = second as Hypothesis['fault_code'];
  record.result.evidence.find((item) => item.metric === 'signature_p_fan_mismatch')!.value =
    probability;
  return record;
}

describe('fan confidence stops at medium (buyer round 2, A2)', () => {
  it.each([
    ['fan loss leading, mismatch second', 'FAULT_F01', 'FAULT_F07', 'Orta'],
    ['mismatch leading, fan loss second', 'FAULT_F07', 'FAULT_F01', 'Orta'],
    // Engine measurement: 14 of 20 late fan losses under hard conditions came out as
    // mismatch at high probability with no fan-loss candidate, so mismatch alone is capped too.
    ['mismatch alone', 'FAULT_F07', 'FAULT_F05', 'Orta'],
    ['fan loss alone', 'FAULT_F01', 'FAULT_F05', 'Yüksek'],
    ['another cause', 'FAULT_F05', 'FAULT_F01', 'Yüksek'],
  ])('%s → %s', (_, top, second, band) => {
    render(<ResultBrief record={leading(top, second)} />);
    const brief = screen.getByRole('region', { name: 'Özet' });
    expect(within(brief).getByText(new RegExp(`${band} güven \\(simülasyonda`))).toBeVisible();
    const note = within(brief).queryByText(new RegExp(FAN_CAP_NOTE.slice(0, 40)));
    expect(note !== null).toBe(band === 'Orta');
  });
  it('leaves a medium or low probability where it was', () => {
    render(<ResultBrief record={leading('FAULT_F07', 'FAULT_F01', 0.6)} />);
    const brief = screen.getByRole('region', { name: 'Özet' });
    expect(within(brief).getByText(/Orta güven/)).toBeVisible();
    expect(within(brief).queryByText(new RegExp(FAN_CAP_NOTE.slice(0, 40)))).toBeNull();
    expect(confidenceLevel(0.3, true)).toBe('Düşük');
  });
});

describe('a partial CSV with an anomaly on its own channels (engine 0.10.0, A1)', () => {
  it('says what the measured channels show and that no cause could be named', () => {
    expect(partial.engine_version).toBe('0.10.0');
    render(<ResultBrief record={partial} />);
    const brief = screen.getByRole('region', { name: 'Özet' });
    expect(
      within(brief).getByText(
        'Giriş sıcaklığı 3 dakikalık pencerede ortalama 2 °C yükseldi (ilk üçte birden son ' +
          'üçte bire). Ölçülmeyen kanallar yüzünden neden belirlenemedi.',
      ),
    ).toBeVisible();
    expect(
      within(brief).getByText(
        'Neden belirlenemedi: kaynak teşhis için gereken kanalları ölçmüyor.',
      ),
    ).toBeVisible();
    const checks = within(brief)
      .getAllByRole('listitem')
      .map((item) => item.textContent);
    expect(checks).toEqual(partial.result.report!.next_checks);
    expect(checks[0]).toMatch(/^Sıcaklığı yerinde doğrulayın/);
    expect(within(brief).queryByText('Aday nedenlerin kanıtlarını inceleyin.')).toBeNull();
  });
  it('never asks to review candidates that do not exist', () => {
    const report = structuredClone(partial.result.report!);
    report.next_checks = [];
    expect(fallbackCheck(report)).toBe(
      'Gözlemleri yerinde doğrulayın; kanıtları aşağıda inceleyin.',
    );
    expect(fallbackCheck({ ...report, status: 'insufficient_data' })).toBe(
      'Gözlemlerde belirtilen veri sorunlarını giderip analizi yeniden çalıştırın.',
    );
    expect(fallbackCheck({ ...report, status: 'clear' })).toBe('Rutin izlemeye devam edin.');
    expect(fallbackCheck(data.record.result.report!)).toBe(
      'Aday nedenlerin kanıtlarını inceleyin.',
    );
  });
});

describe('uploaded file notice (A6)', () => {
  it('says in the summary that only the last rows of the file were analysed', () => {
    render(<ResultBrief record={partial} />);
    expect(
      screen.getByText(
        'Kaynak dosya: unite-3-ocak.csv. Dosyadaki 240 satırdan yalnız son 180 satır incelendi; ' +
          'önceki satırlar teşhise girmedi.',
      ),
    ).toHaveClass('notice', 'warn');
  });
  it('says the whole file was read when it was, and is absent for other sources', () => {
    expect(uploadNote({ ...partial.upload!, total_rows: 180 })).toBe(
      'Kaynak dosya: unite-3-ocak.csv. Dosyadaki 180 satırın tamamı incelendi.',
    );
    expect(uploadNote({ ...partial.upload!, total_rows: 100000, analyzed_rows: 600 })).toMatch(
      /Dosyadaki 100\.000 satırdan yalnız son 600 satır/,
    );
    render(<ResultBrief record={data.record} />);
    expect(screen.queryByText(/Kaynak dosya:/)).toBeNull();
  });
});
