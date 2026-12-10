/**
 * Buyer round 3: the review queue holds only what needs a look (A1), a clean partial file
 * is a calm result (A2), measured load explains a rise (A3), the list names the cause in
 * the report's words (A4), and uploads have their own site asset (A5).
 */
import { render, screen, waitFor, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { describe, expect, it, vi } from 'vitest';
import type { Incident, RecordAnalysis, Schema } from '../src/api/types';
import { auditReason, likelyCause } from '../src/labels';
import { AssetList } from '../src/Assets';
import { Operations } from '../src/Operations';
import { IncidentList, NewAnalysis } from '../src/pages';
import { ResultBrief, whatHappened } from '../src/Report';
import { assetPage, data, session } from './fixtures';
import siteFixture from './fixtures/partial-site.json';

/** Real engine 0.11.0 records: 4-channel site files through the CSV route (180 rows each). */
const site = siteFixture as unknown as Record<'calm' | 'capacity' | 'load', RecordAnalysis>;

function codes(record: RecordAnalysis) {
  return record.result.report!.observations.map((item) => item.code);
}

function row(record: RecordAnalysis, extra: Partial<Incident> = {}): Incident {
  return {
    ...data.incident,
    incident_id: record.result.incident_id,
    asset_id: record.request.window.asset_id,
    latest_run_id: record.run_id,
    latest_report_status: record.result.report!.status,
    latest_fault_code: null,
    latest_capacity_limit: codes(record).includes('COOLING_CAPACITY_LIMIT'),
    latest_source_name: record.upload?.file_name ?? null,
    latest_observation_codes: codes(record),
    auto_closed: false,
    ...extra,
  };
}

describe('review queue (A1, A4)', () => {
  it('opens on incidents that wait for review and explains an empty queue', async () => {
    const current = session();
    const list = vi
      .spyOn(current.api, 'incidents')
      .mockResolvedValue({ items: [], limit: 10, offset: 0 });
    render(<IncidentList api={current.api} />);
    expect(
      await screen.findByText(/İnceleme bekleyen olay yok\. Belirti bulunmayan sonuçlar otomatik/),
    ).toBeVisible();
    expect(list).toHaveBeenCalledExactlyOnceWith('pending', 0);
    expect(screen.getByLabelText('Durum filtresi')).toHaveDisplayValue(
      'İnceleme bekleyenler (açık ve inceleniyor)',
    );
  });

  it('marks auto-closed incidents and names each partial result as the report does', async () => {
    const current = session();
    vi.spyOn(current.api, 'incidents').mockResolvedValue({
      items: [
        row(site.calm, { status: 'closed', auto_closed: true }),
        row(site.capacity),
        row(site.load),
        row(site.load, {
          incident_id: 'INC-measured-only',
          latest_observation_codes: ['MEASURED_TEMPERATURE_RISE', 'QUALITY_UNMEASURED_CHANNELS'],
        }),
      ],
      limit: 10,
      offset: 0,
    });
    render(<IncidentList api={current.api} />);
    const rows = (await screen.findAllByRole('row')).slice(1);
    const cells = rows.map((item) =>
      within(item)
        .getAllByRole('cell')
        .slice(1, 4)
        .map((cell) => cell.textContent),
    );
    expect(cells).toEqual([
      [
        'KapalıOtomatik · incelenecek bulgu yok',
        'Belirti yok (kısmi kapsam)',
        'Belirti yok (kısmi kapsam)',
      ],
      ['Açık', 'İnceleme gerekli', 'Soğutma kapasitesi sınırda'],
      ['Açık', 'İnceleme gerekli', 'Yük artışıyla uyumlu'],
      ['Açık', 'İnceleme gerekli', 'Neden belirlenemedi (kısmi kapsam)'],
    ]);
    expect(
      within(rows[0]!).getByText('Belirti yok (kısmi kapsam)', { selector: '.badge' }),
    ).toHaveClass('neutral');
    // The calm result does not count as needing attention.
    expect(
      screen.getByText(/^Bu sayfada 4 olay · 3 inceleme bekliyor · 3 dikkat gerektiriyor$/),
    ).toBeVisible();
  });

  it('uses the same words and badge on the operations center', async () => {
    const api = session().api;
    vi.spyOn(api, 'incidents').mockResolvedValue({
      items: [row(site.calm, { status: 'closed', auto_closed: true }), row(site.load)],
      limit: 10,
      offset: 0,
    });
    render(<Operations api={api} />);
    const links = await screen.findAllByRole('link', { name: /INC-/ });
    expect(links.map((link) => link.querySelector('strong')?.textContent)).toEqual([
      'Belirti yok (kısmi kapsam)',
      'Yük artışıyla uyumlu',
    ]);
    expect(
      within(links[0]!).getByText('Belirti yok (kısmi kapsam)', { selector: '.badge' }),
    ).toHaveClass('neutral');
    expect(within(links[0]!).queryByText('Veri yetersiz')).toBeNull();
  });

  it('keeps the older wording where the report has no partial-source codes', () => {
    expect(likelyCause('needs_review')).toBe('Destekli aday yok');
    expect(likelyCause('insufficient_data')).toBe('Veri yetersiz');
    expect(likelyCause('insufficient_data', null, false, ['QUALITY_MISSING_VALUES'])).toBe(
      'Veri yetersiz',
    );
  });

  it('shows the automatic closing reason in Turkish', () => {
    expect(
      auditReason('Analysis window recorded; closed automatically because nothing needs review'),
    ).toBe('Analiz penceresi kaydedildi; incelenecek bulgu olmadığı için olay otomatik kapatıldı');
  });

  it('shows the automatic reopening reason in Turkish (0.25.2)', () => {
    expect(auditReason('A later analysis needs review; reopened automatically')).toBe(
      'Sonraki bir analiz inceleme gerektiriyor; olay otomatik yeniden açıldı',
    );
  });
});

describe('a clean partial file is a calm result (A2)', () => {
  it('says nothing was found on the measured channels, not "Veri yetersiz"', () => {
    expect(site.calm.engine_version).toBe('0.11.0');
    const { container } = render(<ResultBrief record={site.calm} />);
    const brief = screen.getByRole('region', { name: 'Özet' });
    expect(container.querySelector('.result-brief')).toHaveClass('partial_clear');
    expect(
      within(brief).getByText('Belirti yok (kısmi kapsam)', { selector: '.badge' }),
    ).toHaveClass('neutral');
    expect(whatHappened(site.calm)).toBe(site.calm.result.report!.observations[0]!.message);
    expect(whatHappened(site.calm)).toMatch(/^Ölçülen kanallarda belirti yok: giriş sıcaklığı/);
    expect(within(brief).getByText('Arıza belirtisi yok')).toBeVisible();
    expect(
      within(brief).getByText(/Ölçülmeyen taraftaki bir arıza dışlanamaz; küçük arızalar/),
    ).toBeVisible();
    expect(within(brief).queryByText(/Veri yetersiz/)).toBeNull();
  });
});

describe('measured load explains a rise (A3)', () => {
  it('ties a rise near capacity to the load instead of "no cause"', () => {
    const text = whatHappened(site.capacity);
    expect(text).toMatch(
      /Isınma, BT yükünün soğutma kapasitesine yaklaşmasıyla uyumlu \(son bölümde %\d+\)\. Ölçülmeyen kanallar yüzünden başka bir neden dışlanamadı\.$/,
    );
    expect(text).not.toMatch(/neden belirlenemedi/);
    render(<ResultBrief record={site.capacity} />);
    expect(screen.getByText('Soğutma kapasitesi sınırda')).toBeVisible();
  });

  it('says the rise fits the load increase when the load rose', () => {
    const text = whatHappened(site.load);
    expect(text).toMatch(/BT yükü ortalama [\d,]+ kW arttı; artış yük artışıyla uyumlu\./);
    expect(text).toMatch(/başka bir neden dışlanamadı\.$/);
    render(<ResultBrief record={site.load} />);
    const brief = screen.getByRole('region', { name: 'Özet' });
    expect(within(brief).getByText('Yük artışıyla uyumlu')).toBeVisible();
    expect(within(brief).getByText(/arıza\s+adayı değil/)).toBeVisible();
    expect(within(brief).queryByText(/^Neden belirlenemedi/)).toBeNull();
  });
});

describe('uploads have their own site asset (A5)', () => {
  function catalog() {
    const page = structuredClone(assetPage);
    const upload = structuredClone(page.items[0]!);
    upload.asset_id = 'site-upload-01';
    upload.definition = {
      ...upload.definition!,
      asset_id: 'site-upload-01',
      name: 'Saha verisi (yüklenen)',
      location: 'Panelden yüklenen CSV dosyaları',
      source: 'site',
      model: null,
    };
    page.items.unshift(upload);
    return page;
  }

  it('sends files to the site asset and scenarios to a synthetic unit', async () => {
    const current = session();
    vi.mocked(current.api.assets).mockResolvedValue(catalog());
    const analyzeCsv = vi.spyOn(current.api, 'analyzeCsv').mockReturnValue(new Promise(() => {}));
    const analyze = vi.spyOn(current.api, 'analyze').mockReturnValue(new Promise(() => {}));
    const user = userEvent.setup();
    render(<NewAnalysis session={current} />);
    const upload = await screen.findByLabelText('Ekipman');
    const scenario = await screen.findByLabelText('Sentetik ünite');
    const options = (select: HTMLElement) =>
      within(select)
        .getAllByRole('option')
        .map((option) => (option as HTMLOptionElement).value);
    await waitFor(() => expect(upload).toHaveValue('site-upload-01'));
    expect(options(upload)).toEqual(['site-upload-01']);
    expect(scenario).toHaveValue('synthetic-unit-01');
    expect(options(scenario)).toEqual(['synthetic-unit-01', 'synthetic-unit-02']);
    expect(
      screen.getByRole('group', { name: 'Saha verisi (yüklenen) analiz ayarları' }),
    ).toBeVisible();
    const card = within(screen.getByRole('region', { name: 'CSV dosyasından analiz' }));
    await user.upload(
      card.getByLabelText('CSV dosyası'),
      new File(
        [
          [
            'zaman,inlet_c,return_c,supply_c,it_load_kw',
            '2026-01-01T08:00:00+03:00,22.1,30.0,18.0,4.1',
            '2026-01-01T08:00:01+03:00,22.2,30.1,18.0,4.1',
            '2026-01-01T08:00:02+03:00,22.2,30.1,18.1,4.2',
          ].join('\n'),
        ],
        'site.csv',
      ),
    );
    await waitFor(() =>
      expect(card.getByRole('button', { name: 'CSV dosyasını analiz et' })).toBeEnabled(),
    );
    await user.click(card.getByRole('button', { name: 'CSV dosyasını analiz et' }));
    expect(analyzeCsv).toHaveBeenCalledWith(
      expect.objectContaining({ asset_id: 'site-upload-01' }),
    );
    await user.click(screen.getByRole('button', { name: 'Analizi başlat ve kaydet' }));
    expect(analyze).toHaveBeenCalledWith(
      expect.objectContaining({ asset_id: 'synthetic-unit-01' }),
    );
  });

  it('opens on a site asset from its page and keeps scenarios synthetic', async () => {
    const current = session();
    vi.mocked(current.api.assets).mockResolvedValue(catalog());
    render(<NewAnalysis session={current} initialAsset="site-upload-01" />);
    await waitFor(() => expect(screen.getByLabelText('Ekipman')).toHaveValue('site-upload-01'));
    expect(screen.getByLabelText('Sentetik ünite')).toHaveValue('synthetic-unit-01');
    expect(screen.queryByRole('alert')).toBeNull();
  });

  it('says where files go when no site asset is configured', async () => {
    const current = session();
    render(<NewAnalysis session={current} />);
    await waitFor(() => expect(screen.getByLabelText('Ekipman')).toHaveValue('synthetic-unit-01'));
    expect(
      screen.getByText(/Yapılandırmada saha ekipmanı yok; dosya seçilen üniteye/),
    ).toBeVisible();
    const page: Schema['AssetSummary'][] = assetPage.items;
    expect(page.every((item) => item.definition?.source === 'synthetic')).toBe(true);
  });
});

describe('the site asset is labelled as site data (final buyer review, A1)', () => {
  function catalog() {
    const page = structuredClone(assetPage);
    const upload = structuredClone(page.items[0]!);
    upload.asset_id = 'site-upload-01';
    upload.definition = {
      ...upload.definition!,
      asset_id: 'site-upload-01',
      name: 'Saha verisi (yüklenen)',
      location: 'Panelden yüklenen CSV dosyaları',
      source: 'site',
      model: null,
    };
    page.items.unshift(upload);
    page.items.push({
      ...structuredClone(page.items[1]!),
      asset_id: 'legacy-01',
      definition: null,
    });
    return page;
  }

  it('names the kind of each card on the operations center', async () => {
    const api = session().api;
    vi.mocked(api.assets).mockResolvedValue(catalog());
    vi.spyOn(api, 'incidents').mockResolvedValue({ items: [], limit: 10, offset: 0 });
    const { container } = render(<Operations api={api} />);
    await screen.findByRole('heading', { name: 'Ekipman filosu' });
    const kinds = [...container.querySelectorAll('.fleet-unit .unit-model')].map(
      (item) => item.textContent,
    );
    expect(kinds).toEqual(['SAHA VERİSİ', 'SANAL ÜNİTE', 'SANAL ÜNİTE', 'GÖZLENEN KİMLİK']);
    expect(screen.getByText(/saha verisi kartı panelden yüklenen dosyaları toplar/)).toBeVisible();
    expect(screen.queryByText(/^Kartlar sanal modellerdir/)).toBeNull();
  });

  it('names the kind of each card on the asset list', async () => {
    const api = session().api;
    vi.mocked(api.assets).mockResolvedValue(catalog());
    const { container } = render(<AssetList api={api} />);
    await screen.findByRole('link', { name: 'Saha verisi (yüklenen)' });
    const kinds = [...container.querySelectorAll('.asset-card .eyebrow')].map(
      (item) => item.textContent,
    );
    expect(kinds).toEqual([
      'SAHA VERİSİ',
      'YAPILANDIRILMIŞ / SENTETİK',
      'YAPILANDIRILMIŞ / SENTETİK',
      'YALNIZCA GEÇMİŞTE GÖZLENDİ',
    ]);
  });
});
