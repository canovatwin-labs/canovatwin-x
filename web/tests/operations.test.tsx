import { render, screen } from '@testing-library/react';
import { describe, expect, it, vi } from 'vitest';
import { Operations } from '../src/Operations';
import { assetPage, data, session } from './fixtures';

describe('operations center', () => {
  it('shows recorded counts and honest empty states without fabricated telemetry', async () => {
    const api = session('reader').api;
    vi.spyOn(api, 'incidents').mockResolvedValue({ items: [], limit: 10, offset: 0 });
    const run = vi.spyOn(api, 'run');
    render(<Operations api={api} />);
    expect(await screen.findByText(/^Henüz olay kaydı yok\./)).toBeVisible();
    expect(screen.getAllByText('Henüz ölçüm kaydedilmedi')).toHaveLength(2);
    expect(screen.getByText(/^Son 0 olay · 0 açık veya inceleniyor · 0 kapalı$/)).toBeVisible();
    expect(run).not.toHaveBeenCalled();
  });
  it('drops the blocks other screens already show', async () => {
    const api = session().api;
    const agents = vi.spyOn(api, 'agents');
    vi.spyOn(api, 'incidents').mockResolvedValue({ items: [data.incident], limit: 10, offset: 0 });
    const run = vi.spyOn(api, 'run');
    const { container } = render(<Operations api={api} />);
    expect(await screen.findByRole('heading', { name: 'Son olaylar' })).toBeVisible();
    // The plant view lives on the incident pages, the expert catalogue on its own page,
    // and the open/closed count is one line in "Son olaylar".
    expect(screen.queryByText('Kaydedilmiş tesis görünümü')).toBeNull();
    expect(screen.queryByRole('heading', { name: 'Çalışan uzmanlar' })).toBeNull();
    expect(screen.queryByRole('heading', { name: 'Operasyon kuyruğu' })).toBeNull();
    expect(screen.queryByRole('img')).toBeNull();
    expect(run).not.toHaveBeenCalled();
    expect(agents).not.toHaveBeenCalled();
    expect(container.querySelector('.ops-kpis')).toBeNull();
    expect(screen.getByText(/^2 ekipman · 0 kayıtlı analiz$/)).toBeVisible();
    expect(screen.getByText(/^Son 1 olay · 1 açık veya inceleniyor · 0 kapalı$/)).toBeVisible();
    expect(screen.getByRole('link', { name: 'Tümünü aç ↗' })).toHaveAttribute(
      'href',
      '#/incidents',
    );
  });
  it('names the likely cause of each recent incident, not only its identifier', async () => {
    const api = session().api;
    const base = data.incident;
    vi.spyOn(api, 'incidents').mockResolvedValue({
      items: [
        base,
        {
          ...base,
          incident_id: 'INC-0000000000000002',
          latest_report_status: 'insufficient_data',
          latest_fault_code: null,
        },
        {
          ...base,
          incident_id: 'INC-0000000000000003',
          latest_fault_code: null,
          latest_capacity_limit: true,
        },
        {
          ...base,
          incident_id: 'INC-0000000000000004',
          latest_report_status: 'clear',
          latest_fault_code: null,
        },
      ],
      limit: 10,
      offset: 0,
    });
    render(<Operations api={api} />);
    const rows = await screen.findAllByRole('link', { name: /INC-/ });
    expect(rows.map((row) => row.querySelector('strong')?.textContent)).toEqual([
      'Fan komutu / geri bildirim uyumsuzluğu',
      'Veri yetersiz',
      'Soğutma kapasitesi sınırda',
      'Arıza bulunmadı',
    ]);
    expect(rows[0]).toHaveTextContent(`synthetic-unit-01 · ${base.incident_id}`);
  });
  it('does not invent a model for an observed-only asset', async () => {
    const api = session().api;
    vi.mocked(api.assets).mockResolvedValue({
      ...assetPage,
      items: [{ ...assetPage.items[0]!, definition: null }],
    });
    vi.spyOn(api, 'incidents').mockResolvedValue({ items: [], limit: 10, offset: 0 });
    render(<Operations api={api} />);
    expect(await screen.findByText('GÖZLENEN KİMLİK')).toBeVisible();
    expect(screen.queryByText('SANAL ÜNİTE')).not.toBeInTheDocument();
  });
  it('surfaces failed overview requests with a retry action', async () => {
    const api = session().api;
    vi.spyOn(api, 'incidents').mockRejectedValue(new Error('Olaylar okunamadı'));
    render(<Operations api={api} />);
    expect(await screen.findByRole('alert')).toHaveTextContent('Olaylar okunamadı');
    expect(screen.queryByText('Ekipman filosu')).not.toBeInTheDocument();
  });
});

import { fireEvent } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { TelemetryChart } from '../src/Telemetry';

describe('interactive measurement charts', () => {
  it('toggles series without changing or imputing the measurements', async () => {
    const { container } = render(<TelemetryChart samples={data.record.request.window.samples} />);
    const toggle = screen.getByRole('button', { name: 'Referans' });
    await userEvent.click(toggle);
    expect(toggle).toHaveAttribute('aria-pressed', 'false');
    expect(container.querySelector('.series.reference')).toHaveAttribute('visibility', 'hidden');
    await userEvent.click(toggle);
    expect(toggle).toHaveAttribute('aria-pressed', 'true');
  });
  it('reads the selected stored sample and leaves missing readings explicit', () => {
    const samples = structuredClone(data.record.request.window.samples.slice(0, 3));
    samples[2]!.inlet_c = null;
    render(<TelemetryChart samples={samples} />);
    fireEvent.change(screen.getByRole('slider', { name: 'Sıcaklık seyri ölçüm seçimi' }), {
      target: { value: '2' },
    });
    expect(screen.getByRole('status')).toHaveTextContent('Giriş: — °C');
  });
});
