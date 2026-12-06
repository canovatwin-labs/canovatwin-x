import { waitFor, fireEvent, render, screen, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { expect, it, vi } from 'vitest';
import { NewAnalysis, IncidentList } from '../src/pages';
import { PlantSnapshot } from '../src/Overview';
import { TelemetryChart, seriesSegments } from '../src/Telemetry';
import { data, session } from './fixtures';

it('sends editable dynamic settings and updates the experiment briefing', async () => {
  const current = session();
  const analyze = vi.spyOn(current.api, 'analyze').mockResolvedValue(data.record);
  const user = userEvent.setup();
  render(<NewAnalysis session={current} />);
  await screen.findByLabelText('Ekipman');
  await waitFor(() =>
    expect(screen.getByRole('button', { name: 'Analizi başlat ve kaydet' })).toBeEnabled(),
  );
  await user.selectOptions(screen.getByLabelText('İş yükü profili'), 'batch');
  fireEvent.change(screen.getByLabelText('Temel IT yükü (kW)'), { target: { value: '6.4' } });
  fireEvent.change(screen.getByLabelText('Ortam sıcaklığı (°C)'), { target: { value: '35' } });
  fireEvent.change(screen.getByLabelText('Fan zaman sabiti (sn)'), { target: { value: '12' } });
  expect(screen.getByText('12 sn zaman sabiti')).toBeVisible();
  await user.click(screen.getByRole('button', { name: 'Analizi başlat ve kaydet' }));
  expect(analyze).toHaveBeenCalledExactlyOnceWith(
    expect.objectContaining({
      conditions: { workload: 'batch', baseline_load_kw: 6.4, ambient_c: 35, fan_response_s: 12 },
    }),
  );
});

it('reference mode omits dynamic settings and retains the original generator', async () => {
  const current = session();
  const analyze = vi.spyOn(current.api, 'analyze').mockResolvedValue(data.record);
  const user = userEvent.setup();
  render(<NewAnalysis session={current} />);
  await screen.findByLabelText('Ekipman');
  await waitFor(() =>
    expect(screen.getByRole('button', { name: 'Analizi başlat ve kaydet' })).toBeEnabled(),
  );
  await user.selectOptions(screen.getByLabelText('Simülasyon modeli'), 'reference');
  expect(screen.queryByLabelText('İş yükü profili')).toBeNull();
  await user.click(screen.getByRole('button', { name: 'Analizi başlat ve kaydet' }));
  expect(analyze).toHaveBeenCalledExactlyOnceWith({
    asset_id: 'synthetic-unit-01',
    scenario: 'fan_loss',
    count: 360,
    seed: 42,
    profile: 'mvp12',
  });
});

it.each(['', '41'])('rejects invalid conditions (%s) without issuing a mutation', async (value) => {
  const current = session();
  const analyze = vi.spyOn(current.api, 'analyze');
  render(<NewAnalysis session={current} />);
  await screen.findByLabelText('Ekipman');
  await waitFor(() =>
    expect(screen.getByRole('button', { name: 'Analizi başlat ve kaydet' })).toBeEnabled(),
  );
  fireEvent.change(screen.getByLabelText('Ortam sıcaklığı (°C)'), { target: { value } });
  fireEvent.submit(
    screen.getByRole('button', { name: 'Analizi başlat ve kaydet' }).closest('form')!,
  );
  expect(await screen.findByRole('alert')).toHaveTextContent('Çalışma koşullarını');
  expect(analyze).not.toHaveBeenCalled();
});

it('shows missing last observations and warns about a stale snapshot', () => {
  const record = structuredClone(data.record);
  const last = record.request.window.samples.at(-1)!;
  last.inlet_c = null;
  record.request.as_of = new Date(Date.parse(last.timestamp) + 75_000).toISOString();
  render(<PlantSnapshot record={record} />);
  expect(screen.getByText('Giriş — °C')).toBeVisible();
  expect(screen.getByText(/75 sn gerisinde/)).toBeVisible();
  expect(screen.getByText('Canlı bağlantı yok')).toBeVisible();
});

it('shows persisted experiment conditions rather than form defaults', async () => {
  const record = structuredClone(data.record);
  record.generation = {
    asset_id: 'synthetic-unit-01',
    generator_version: 'dynamic-1.0',
    scenario: 'fan_loss',
    seed: 17,
    count: 120,
    start: record.request.window.samples[0]!.timestamp,
    conditions: { workload: 'batch', baseline_load_kw: 6, ambient_c: 35, fan_response_s: 12 },
  };
  const user = userEvent.setup();
  render(<PlantSnapshot record={record} />);
  await user.click(screen.getByText('Kayıtlı deney koşulları'));
  expect(screen.getByText('12 sn')).toBeVisible();
  expect(screen.getByText(/Toplu işlem · Tohum 17/)).toBeVisible();
});

it('gives each chart a unique accessible title and preserves missing power readings', () => {
  const samples = structuredClone(data.record.request.window.samples.slice(0, 3));
  samples[1]!.cooling_kw = null;
  expect(seriesSegments(samples, 'cooling_kw').map((s) => s.length)).toEqual([1, 1]);
  render(
    <>
      <TelemetryChart samples={samples} kind="power" />
      <TelemetryChart samples={samples} kind="fan" />
    </>,
  );
  const power = screen.getByRole('img', { name: /Kayıtlı IT yükü ve soğutma gücü/ });
  const fan = screen.getByRole('img', { name: /Kayıtlı fan komutu ve geri bildirimi/ });
  expect(power.getAttribute('aria-labelledby')).not.toEqual(fan.getAttribute('aria-labelledby'));
});

it('opens on the review queue, with no plant view or charts above it', async () => {
  const current = session();
  vi.spyOn(current.api, 'incidents').mockResolvedValue({
    items: [data.incident],
    limit: 10,
    offset: 0,
  });
  const run = vi.spyOn(current.api, 'run');
  const { container } = render(<IncidentList api={current.api} />);
  expect(await screen.findByRole('table')).toBeVisible();
  // The external review measured the table about 1,400 px down the page. Technician
  // feedback counts come after the queue, never above it.
  expect(screen.getAllByRole('heading').map((h) => h.textContent)).toEqual([
    'Olay incelemeleri',
    'İnceleme kuyruğu',
    'Teknisyen geri bildirimi',
  ]);
  expect(screen.queryByText('Kaydedilmiş tesis görünümü')).toBeNull();
  expect(screen.queryByRole('img')).toBeNull();
  expect(container.querySelector('.stats')).toBeNull();
  expect(run).not.toHaveBeenCalled();
  expect(
    screen.getByText(/^Bu sayfada 1 olay · 1 inceleme bekliyor · 1 dikkat gerektiriyor$/),
  ).toBeVisible();
});

it('leaves the time and sample count to the incident header in the detail view', () => {
  const record = structuredClone(data.record);
  const { unmount } = render(<PlantSnapshot record={record} />);
  expect(screen.getByText(/Son kaydedilen ölçüm · /)).toBeVisible();
  expect(screen.getByText(/kayıtlı örnek · 1 sanal ekipman/)).toBeVisible();
  unmount();
  render(<PlantSnapshot record={record} inDetail />);
  expect(screen.getByText('Penceredeki son ölçüm')).toBeVisible();
  expect(screen.queryByText(/Son kaydedilen ölçüm · /)).toBeNull();
  expect(screen.queryByText(/kayıtlı örnek/)).toBeNull();
});

it('counts technician feedback of closed incidents below the queue', async () => {
  const current = session();
  vi.spyOn(current.api, 'incidents').mockResolvedValue({ items: [], limit: 10, offset: 0 });
  vi.spyOn(current.api, 'feedback').mockResolvedValue({
    closed: 7,
    confirmed: 3,
    false_alarm: 2,
    other_cause: 1,
    unknown: 0,
    without_feedback: 1,
    auto_closed: 4,
  });
  render(<IncidentList api={current.api} />);
  const section = await screen.findByRole('region', { name: 'Teknisyen geri bildirimi' });
  await waitFor(() => expect(within(section).getByText('Yanlış alarm')).toBeVisible());
  const counts = Object.fromEntries(
    [...section.querySelectorAll('dl > div')].map((item) => [
      item.querySelector('dt')!.textContent,
      item.querySelector('dd')!.textContent,
    ]),
  );
  expect(counts).toEqual({
    'Kişinin kapattığı olay': '7',
    'Doğru teşhis': '3',
    'Yanlış alarm': '2',
    'Başka neden': '1',
    Bilinmiyor: '0',
    'Geri bildirimsiz': '1',
    'Otomatik kapanan': '4',
  });
  expect(section).toHaveTextContent('analiz sonucunu değiştirmez');
  expect(section).toHaveTextContent('otomatik kapanan olaylar ayrı sayılır');
});
