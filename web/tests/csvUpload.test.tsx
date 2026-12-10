import { act, fireEvent, render, screen, waitFor, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { describe, expect, it, vi } from 'vitest';
import { ApiError } from '../src/api/client';
import {
  CSV_CHANNELS,
  CSV_MAX_BYTES,
  csvHeader,
  dataRows,
  detectFormat,
  guessMapping,
} from '../src/CsvUpload';
import { NewAnalysis } from '../src/pages';
import { assetPage, data, deferred, session } from './fixtures';

const CSV = [
  '﻿"zaman",inlet_c,Referans giriş sıcaklığı,fan_command_pct,kw',
  '2026-01-01T08:00:00+03:00,22.1,22.0,40,4.1',
  '2026-01-01T08:00:01+03:00,22.2,22.0,40,4.1',
  '2026-01-01T08:00:02+03:00,22.2,22.1,41,4.2',
].join('\n');

function card() {
  return within(screen.getByRole('region', { name: 'CSV dosyasından analiz' }));
}

async function ready(current = session()) {
  render(<NewAnalysis session={current} />);
  await screen.findByLabelText('Ekipman');
  await waitFor(() => expect(card().getByLabelText('CSV dosyası')).toBeEnabled());
  return current;
}

async function choose(text = CSV, name = 'site.csv') {
  const user = userEvent.setup();
  await user.upload(card().getByLabelText('CSV dosyası'), new File([text], name));
  return user;
}

describe('CSV upload card', () => {
  it('reads the header and pre-maps columns by channel name or Turkish label', () => {
    const header = csvHeader(CSV);
    expect(header).toEqual([
      'zaman',
      'inlet_c',
      'Referans giriş sıcaklığı',
      'fan_command_pct',
      'kw',
    ]);
    const guess = guessMapping(header);
    expect(guess.timestamp).toBe('zaman');
    expect(guess.channels.inlet_c).toBe('inlet_c');
    expect(guess.channels.reference_inlet_c).toBe('Referans giriş sıcaklığı');
    expect(guess.channels.cooling_kw).toBe('');
    expect(CSV_CHANNELS).toHaveLength(11);
  });

  it('shows the limits on screen before any file is chosen', async () => {
    await ready();
    const limits = card().getByRole('list');
    expect(limits).toHaveTextContent('En fazla 1 MB');
    expect(limits).toHaveTextContent('virgül ya da noktalı virgülle ayrılmış');
    expect(limits).toHaveTextContent('Ofseti olmayan zamanlar seçilen saat diliminde okunur');
    expect(limits).toHaveTextContent('Ondalık ayırıcı nokta (22.5) ya da virgül (22,5)');
    expect(limits).toHaveTextContent('analizde yalnız son 3–600 satır incelenir');
    expect(limits).toHaveTextContent('11 kanalın hepsi yoksa fiziksel teşhis yapılmaz');
    expect(limits).toHaveTextContent('"neden belirlenemedi" diye bildirilir');
    expect(limits).toHaveTextContent('12 saatten uzun pencerede de "belirti yok" denmez');
    expect(card().getByRole('button', { name: 'CSV dosyasını analiz et' })).toBeDisabled();
  });

  it('maps channels with simple selects and sends the mapping to the validator', async () => {
    const current = await ready();
    const pending = deferred<typeof data.record>();
    const analyzeCsv = vi.spyOn(current.api, 'analyzeCsv').mockReturnValue(pending.promise);
    const user = await choose();
    expect(await card().findByText(/site\.csv: 5 sütun, 3 veri satırı okundu/)).toBeVisible();
    expect(
      card().getByText(/3\/11 kanal eşlendi; eksik kanallar ölçülmüyor sayılacak/),
    ).toBeVisible();
    const cooling = card().getByLabelText('Soğutma gücü sütunu');
    expect(
      within(cooling)
        .getAllByRole('option')
        .map((o) => o.textContent),
    ).toEqual([
      'Ölçülmüyor',
      'zaman',
      'inlet_c',
      'Referans giriş sıcaklığı',
      'fan_command_pct',
      'kw',
    ]);
    expect(card().getByLabelText('Soğutma gücü birimi')).toBeDisabled();
    await user.selectOptions(cooling, 'kw');
    await user.selectOptions(card().getByLabelText('Soğutma gücü birimi'), 'W');
    await user.selectOptions(card().getByLabelText('Fan komutu sütunu'), '');
    fireEvent.change(card().getByLabelText('İncelenecek son satır sayısı'), {
      target: { value: '3' },
    });
    await user.click(card().getByRole('button', { name: 'CSV dosyasını analiz et' }));
    expect(analyzeCsv).toHaveBeenCalledExactlyOnceWith({
      asset_id: 'synthetic-unit-01',
      // File.text() decodes UTF-8 and drops the byte-order mark.
      csv: CSV.slice(1),
      timestamp_column: 'zaman',
      channels: {
        inlet_c: { column: 'inlet_c', unit: 'degC' },
        reference_inlet_c: { column: 'Referans giriş sıcaklığı', unit: 'degC' },
        cooling_kw: { column: 'kw', unit: 'W' },
      },
      expected_interval_s: 1,
      count: 3,
      delimiter: ',',
      decimal: '.',
      timezone: 'Europe/Istanbul',
      file_name: 'site.csv',
    });
    expect(card().getByRole('button', { name: /CSV doğrulanıyor/ })).toBeDisabled();
    await act(async () => pending.resolve(data.record));
    expect(window.location.hash).toContain(data.incident.incident_id);
  });

  it('shows the validator rejection in Turkish as the server worded it', async () => {
    const current = await ready();
    vi.spyOn(current.api, 'analyzeCsv').mockRejectedValue(
      new ApiError(
        422,
        'CSV_REJECTED',
        'req-1',
        '4. satırdaki zaman damgası ISO 8601 biçiminde değil.',
      ),
    );
    const user = await choose();
    await card().findByText(/5 sütun, 3 veri satırı okundu/);
    await user.click(card().getByRole('button', { name: 'CSV dosyasını analiz et' }));
    expect(await card().findByRole('alert')).toHaveTextContent(
      '4. satırdaki zaman damgası ISO 8601 biçiminde değil.',
    );
  });

  it('refuses an oversized file or a header without columns before calling the API', async () => {
    const current = await ready();
    const analyzeCsv = vi.spyOn(current.api, 'analyzeCsv');
    await choose('x'.repeat(CSV_MAX_BYTES + 1));
    expect(await card().findByRole('alert')).toHaveTextContent('Dosya 1 MB sınırını aşıyor');
    await choose('tek-sutun\n1\n2\n3');
    expect(await card().findByRole('alert')).toHaveTextContent('en az iki sütun');
    expect(card().getByRole('button', { name: 'CSV dosyasını analiz et' })).toBeDisabled();
    expect(analyzeCsv).not.toHaveBeenCalled();
  });

  it('is read-only for readers', async () => {
    render(<NewAnalysis session={session('reader')} />);
    expect(card().getByLabelText('CSV dosyası')).toBeDisabled();
    expect(card().getByRole('button', { name: 'CSV dosyasını analiz et' })).toBeDisabled();
  });

  it('reads a Turkish export: semicolon columns, decimal commas, Istanbul wall-clock time', async () => {
    const turkish =
      'Zaman;Giriş sıcaklığı;kw\n2026-01-01T08:00:00;22,1;4,1\n2026-01-01T08:00:01;22,2;4,1\n';
    expect(detectFormat(turkish)).toEqual({ delimiter: ';', decimal: ',' });
    expect(detectFormat(CSV)).toEqual({ delimiter: ',', decimal: '.' });
    expect(csvHeader(turkish, ';')).toEqual(['Zaman', 'Giriş sıcaklığı', 'kw']);
    expect(dataRows(turkish)).toBe(2);
    const current = await ready();
    const analyzeCsv = vi.spyOn(current.api, 'analyzeCsv').mockReturnValue(new Promise(() => {}));
    const user = await choose(turkish, 'ünite 3.csv');
    expect(await card().findByText(/ünite 3\.csv: 3 sütun, 2 veri satırı okundu/)).toBeVisible();
    expect(card().getByLabelText('Sütun ayırıcı')).toHaveValue(';');
    expect(card().getByLabelText('Ondalık ayırıcı')).toHaveValue(',');
    expect(card().getByLabelText('Ofsetsiz zamanların saat dilimi')).toHaveValue('Europe/Istanbul');
    expect(card().getByLabelText('Giriş sıcaklığı sütunu')).toHaveValue('Giriş sıcaklığı');
    fireEvent.change(card().getByLabelText('İncelenecek son satır sayısı'), {
      target: { value: '3' },
    });
    await user.click(card().getByRole('button', { name: 'CSV dosyasını analiz et' }));
    expect(analyzeCsv).toHaveBeenCalledWith(
      expect.objectContaining({
        timestamp_column: 'Zaman',
        delimiter: ';',
        decimal: ',',
        timezone: 'Europe/Istanbul',
        file_name: 'ünite 3.csv',
      }),
    );
  });

  it('re-reads the header when the separator is changed by hand', async () => {
    await ready();
    const user = await choose();
    await card().findByText(/5 sütun/);
    await user.selectOptions(card().getByLabelText('Sütun ayırıcı'), ';');
    expect(await card().findByRole('alert')).toHaveTextContent('en az iki sütun');
    expect(card().getByLabelText('Ondalık ayırıcı')).toHaveValue(',');
    await user.selectOptions(card().getByLabelText('Sütun ayırıcı'), ',');
    expect(await card().findByText(/5 sütun/)).toBeVisible();
    expect(card().queryByRole('alert')).toBeNull();
  });

  it("pre-selects the asset's own zone and lets offsets be required instead", async () => {
    const current = session();
    const page = structuredClone(assetPage);
    page.items[0]!.definition!.timezone = 'Europe/Berlin';
    vi.mocked(current.api.assets).mockResolvedValue(page);
    await ready(current);
    const analyzeCsv = vi.spyOn(current.api, 'analyzeCsv').mockReturnValue(new Promise(() => {}));
    const user = await choose();
    const zone = await card().findByLabelText('Ofsetsiz zamanların saat dilimi');
    expect(zone).toHaveValue('Europe/Berlin');
    expect(
      within(zone)
        .getAllByRole('option')
        .map((option) => option.textContent),
    ).toEqual([
      'Europe/Berlin (ekipman ayarı)',
      'Europe/Istanbul',
      'UTC',
      'Yok: her zaman damgası ofset taşımalı',
    ]);
    await user.selectOptions(zone, '');
    fireEvent.change(card().getByLabelText('İncelenecek son satır sayısı'), {
      target: { value: '3' },
    });
    await user.click(card().getByRole('button', { name: 'CSV dosyasını analiz et' }));
    expect(analyzeCsv).toHaveBeenCalledWith(expect.objectContaining({ timezone: null }));
  });

  it('warns before upload when the file has more rows than will be analysed', async () => {
    await ready();
    const rows = Array.from(
      { length: 1000 },
      (_, i) =>
        `2026-01-01T08:${String(Math.floor(i / 60)).padStart(2, '0')}:${String(i % 60).padStart(2, '0')}+03:00,22.1,22.0,40,4.1`,
    );
    await choose([CSV.split('\n')[0], ...rows].join('\n'));
    expect(await card().findByRole('status')).toHaveTextContent(
      'Dosyadaki 1.000 satırdan yalnız son 600 satır incelenecek.',
    );
    fireEvent.change(card().getByLabelText('İncelenecek son satır sayısı'), {
      target: { value: '120' },
    });
    expect(card().getByRole('status')).toHaveTextContent('yalnız son 120 satır incelenecek');
  });
});
