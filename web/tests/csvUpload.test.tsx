import { act, fireEvent, render, screen, waitFor, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { describe, expect, it, vi } from 'vitest';
import { ApiError } from '../src/api/client';
import { CSV_CHANNELS, CSV_MAX_BYTES, csvHeader, guessMapping } from '../src/CsvUpload';
import { NewAnalysis } from '../src/pages';
import { data, deferred, session } from './fixtures';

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
    expect(limits).toHaveTextContent('ISO 8601 ve saat dilimiyle');
    expect(limits).toHaveTextContent('Ondalık ayırıcı nokta');
    expect(limits).toHaveTextContent('son 3–600 satır incelenir');
    expect(limits).toHaveTextContent('11 kanalın hepsi yoksa fiziksel teşhis yapılmaz');
    expect(card().getByRole('button', { name: 'CSV dosyasını analiz et' })).toBeDisabled();
  });

  it('maps channels with simple selects and sends the mapping to the validator', async () => {
    const current = await ready();
    const pending = deferred<typeof data.record>();
    const analyzeCsv = vi.spyOn(current.api, 'analyzeCsv').mockReturnValue(pending.promise);
    const user = await choose();
    expect(await card().findByText(/site\.csv: 5 sütun okundu/)).toBeVisible();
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
    await card().findByText(/5 sütun okundu/);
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
});
