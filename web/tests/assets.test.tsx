import { waitFor, render, screen, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { describe, expect, it, vi } from 'vitest';
import { AssetList, AssetWorkspace } from '../src/Assets';
import { IncidentList, NewAnalysis } from '../src/pages';
import { ApiClient } from '../src/api/client';
import { assetPage, data, session } from './fixtures';

describe('asset workspace', () => {
  it('shows configured units without claiming measurements exist', async () => {
    render(<AssetList api={session().api} />);
    expect(await screen.findByRole('link', { name: 'Pilot 02' })).toHaveAttribute(
      'href',
      '#/assets/synthetic-unit-02',
    );
    expect(screen.getAllByText('Henüz ölçüm yok')).toHaveLength(2);
  });
  it('selects an equipment target independently from the physical fault', async () => {
    const current = session();
    const analyze = vi.spyOn(current.api, 'analyze').mockResolvedValue(data.record);
    render(<NewAnalysis session={current} initialAsset="synthetic-unit-02" />);
    const selector = await screen.findByLabelText('Ekipman');
    expect(selector).toHaveValue('synthetic-unit-02');
    await waitFor(() =>
      expect(screen.getByRole('button', { name: 'Analizi başlat ve kaydet' })).toBeEnabled(),
    );
    await userEvent.selectOptions(screen.getByLabelText('Senaryo'), 'cooling_loss');
    await userEvent.click(screen.getByRole('button', { name: 'Analizi başlat ve kaydet' }));
    expect(analyze).toHaveBeenCalledExactlyOnceWith(
      expect.objectContaining({ asset_id: 'synthetic-unit-02', scenario: 'cooling_loss' }),
    );
  });
  it('keeps unknown targets blocked instead of silently selecting a different unit', async () => {
    render(<NewAnalysis session={session()} initialAsset="unknown" />);
    // Both the upload and the scenario selector refuse it (application 0.25.0).
    const alerts = await screen.findAllByRole('alert');
    expect(alerts).toHaveLength(2);
    for (const alert of alerts) expect(alert).toHaveTextContent('yapılandırılmış katalogda yok');
    expect(screen.getByRole('button', { name: 'Analizi başlat ve kaydet' })).toBeDisabled();
    expect(screen.getByLabelText('CSV dosyası')).toBeDisabled();
  });
  it('shows the exact asset record and preserves a missing latest reading', async () => {
    const current = session('reader');
    const record = structuredClone(data.record);
    record.request.window.samples.at(-1)!.inlet_c = null;
    vi.spyOn(current.api, 'asset').mockResolvedValue({
      catalog_version: 'catalog-1.0',
      asset: { ...assetPage.items[0]!, latest_run_id: record.run_id, run_count: 1 },
      channels: [
        {
          field: 'inlet_c',
          name: 'Giriş sıcaklığı',
          unit: '°C',
          illustrative_min: -20,
          illustrative_max: 80,
        },
      ],
    });
    vi.spyOn(current.api, 'run').mockResolvedValue(record);
    const incidents = vi
      .spyOn(current.api, 'assetIncidents')
      .mockResolvedValue({ ...data.runs, items: [data.incident] });
    render(<AssetWorkspace session={current} id={record.request.window.asset_id} />);
    const row = await screen.findByRole('row', { name: /Giriş sıcaklığı/ });
    expect(within(row).getAllByRole('cell')[3]).toHaveTextContent('—');
    expect(incidents).toHaveBeenCalledWith(record.request.window.asset_id, 0);
    expect(screen.getByText(/Canlı ölçüm değildir/)).toBeVisible();
  });
  it('uses query encoding for legacy asset IDs and never places credentials in URLs', async () => {
    const fetch = vi.mocked(globalThis.fetch).mockResolvedValue(new Response('{}'));
    const api = new ApiClient('private-test-key');
    await api.asset('ünite/a?x=1&y=2');
    expect(String(fetch.mock.calls[0]![0])).toBe(
      '/api/v1/assets/detail?asset_id=%C3%BCnite%2Fa%3Fx%3D1%26y%3D2',
    );
    api.close();
  });
});

/** Pilot 01 configured as a site unit: own capacity, resolution and zone; the rest default. */
function siteAssets() {
  const page = structuredClone(assetPage);
  const definition = page.items[0]!.definition!;
  definition.analysis = { nominal_cooling_kw: 40, temperature_resolution_c: 0.5 };
  definition.timezone = 'Europe/Istanbul';
  return page;
}

describe('site settings on screen (buyer round 2, A4)', () => {
  it("shows each unit's capacity, resolution and zone on its card, and where they come from", async () => {
    const current = session();
    vi.mocked(current.api.assets).mockResolvedValue(siteAssets());
    render(<AssetList api={current.api} />);
    const site = await screen.findByRole('group', { name: 'Pilot 01 analiz ayarları' });
    expect(within(site).getByText('40 kW')).toBeVisible();
    expect(within(site).getByText('0,5 °C')).toBeVisible();
    expect(within(site).getByText('Europe/Istanbul')).toBeVisible();
    expect(within(site).getAllByText(/tesis ayarı/)).toHaveLength(2);
    const plain = screen.getByRole('group', { name: 'Pilot 02 analiz ayarları' });
    expect(within(plain).getByText('10 kW')).toBeVisible();
    expect(within(plain).getAllByText('tanımsız')).toHaveLength(2);
    expect(within(plain).getAllByText(/motor varsayılanı/)).toHaveLength(2);
    expect(
      screen.getByText(/Ekipman eklemek veya ayarlarını değiştirmek panelden yapılamaz/),
    ).toBeVisible();
  });
  it('lists every analysis setting on the unit page', async () => {
    const current = session('reader');
    const page = siteAssets();
    vi.spyOn(current.api, 'asset').mockResolvedValue({
      catalog_version: 'catalog-1.0',
      asset: page.items[0]!,
      channels: [],
    });
    vi.spyOn(current.api, 'assetIncidents').mockResolvedValue({ ...data.runs, items: [] });
    render(<AssetWorkspace session={current} id="synthetic-unit-01" />);
    const site = await screen.findByRole('group', { name: 'Pilot 01 analiz ayarları' });
    expect(
      within(site)
        .getAllByRole('term')
        .map((term) => term.textContent),
    ).toEqual([
      'Soğutma kapasitesi',
      'Sıcaklık çözünürlüğü',
      'Anma hava debisi',
      'Yüksek giriş eşiği',
      'Anlamlı sıcaklık artışı',
      'İzinli sensör farkı',
      'Kapasite notu eşiği',
      'Saat dilimi',
    ]);
    expect(within(site).getByText('%70 yük')).toBeVisible();
    expect(within(site).getByText('27 °C')).toBeVisible();
  });
  it('puts the unit and the CSV upload above the synthetic scenario form', async () => {
    const current = session();
    vi.mocked(current.api.assets).mockResolvedValue(siteAssets());
    render(<NewAnalysis session={current} />);
    await screen.findByRole('group', { name: 'Pilot 01 analiz ayarları' });
    expect(screen.getAllByRole('heading', { level: 2 }).map((h) => h.textContent)).toEqual([
      'Ekipman ve analiz ayarları',
      'CSV dosyasından analiz',
      'Sentetik senaryo',
      'Fan performans kaybı',
    ]);
    await userEvent.selectOptions(screen.getByLabelText('Ekipman'), 'synthetic-unit-02');
    expect(
      await screen.findByRole('group', { name: 'Pilot 02 analiz ayarları' }),
    ).toHaveTextContent('10 kW');
  });
  it('names the uploaded file in the review queue', async () => {
    const current = session();
    vi.spyOn(current.api, 'incidents').mockResolvedValue({
      items: [
        { ...data.incident, latest_source_name: 'ünite 3 ocak.csv' },
        { ...data.incident, incident_id: 'INC-other', latest_source_name: null },
      ],
      limit: 10,
      offset: 0,
    });
    render(<IncidentList api={current.api} />);
    const rows = await screen.findAllByRole('row');
    expect(within(rows[1]!).getByText('Dosya: ünite 3 ocak.csv')).toBeVisible();
    expect(within(rows[2]!).queryByText(/Dosya:/)).toBeNull();
  });
});
