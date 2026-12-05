import { useEffect, useRef, useState, type FormEvent } from 'react';
import type { Session } from './App';
import { ErrorNotice } from './components';

/** Canonical channels and the units the dataset validator accepts for each
 * (dataset_intake/models.py CHANNEL_UNITS; tests/api/test_panel_contract.py keeps them equal). */
export const CSV_CHANNELS = [
  ['inlet_c', 'Giriş sıcaklığı', ['degC', 'degF', 'K']],
  ['reference_inlet_c', 'Referans giriş sıcaklığı', ['degC', 'degF', 'K']],
  ['return_c', 'Dönüş sıcaklığı', ['degC', 'degF', 'K']],
  ['supply_c', 'Besleme sıcaklığı', ['degC', 'degF', 'K']],
  ['ambient_c', 'Ortam sıcaklığı', ['degC', 'degF', 'K']],
  ['humidity_pct', 'Bağıl nem', ['pct', 'fraction']],
  ['fan_command_pct', 'Fan komutu', ['pct', 'fraction']],
  ['fan_feedback_pct', 'Fan geri bildirimi', ['pct', 'fraction']],
  ['airflow_m3s', 'Hava debisi', ['m3/s', 'm3/h']],
  ['it_load_kw', 'IT yükü', ['kW', 'W']],
  ['cooling_kw', 'Soğutma gücü', ['kW', 'W']],
] as const;
type Channel = (typeof CSV_CHANNELS)[number][0];
const UNIT_NAMES: Record<string, string> = {
  degC: '°C',
  degF: '°F',
  K: 'K',
  pct: '%',
  fraction: '0–1 oran',
  'm3/s': 'm³/sn',
  'm3/h': 'm³/sa',
  kW: 'kW',
  W: 'W',
};
/** Same numbers the API enforces (dataset_intake/upload.py). */
export const CSV_MAX_BYTES = 1_000_000;
const TIME_NAMES = ['timestamp', 'time', 'zaman', 'tarih', 'datetime', 'zaman_damgasi'];

/** Column names from the first CSV line; quotes and a byte-order mark are removed. */
export function csvHeader(text: string) {
  const first = text.replace(/^\uFEFF/, '').split(/\r?\n/, 1)[0] ?? '';
  return first
    .split(',')
    .map((name) => name.trim().replace(/^"(.*)"$/, '$1'))
    .filter(Boolean);
}

/** Pre-select a column whose name is the channel's own or its Turkish label. */
export function guessMapping(columns: string[]) {
  const lower = (value: string) => value.toLocaleLowerCase('tr-TR');
  const find = (...names: string[]) =>
    columns.find((column) => names.map(lower).includes(lower(column))) ?? '';
  return {
    timestamp: find(...TIME_NAMES),
    channels: Object.fromEntries(CSV_CHANNELS.map(([id, name]) => [id, find(id, name)])) as Record<
      Channel,
      string
    >,
  };
}

export function CsvUpload({
  session,
  assetId,
  assetReady,
}: {
  session: Session;
  assetId: string;
  assetReady: boolean;
}) {
  const writer = session.principal.role === 'writer';
  const [text, setText] = useState('');
  const [fileName, setFileName] = useState('');
  const [columns, setColumns] = useState<string[]>([]);
  const [timestamp, setTimestamp] = useState('');
  const [mapping, setMapping] = useState<Record<Channel, string>>(() => guessMapping([]).channels);
  const [units, setUnits] = useState<Record<Channel, string>>(
    () =>
      Object.fromEntries(CSV_CHANNELS.map(([id, , list]) => [id, list[0]])) as Record<
        Channel,
        string
      >,
  );
  const [interval, setIntervalS] = useState('1');
  const [count, setCount] = useState('600');
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<unknown>();
  const mounted = useRef(true);
  useEffect(() => {
    mounted.current = true;
    return () => {
      mounted.current = false;
    };
  }, []);

  async function choose(file: File | undefined) {
    setError(undefined);
    setText('');
    setColumns([]);
    setFileName(file?.name ?? '');
    if (!file) return;
    if (file.size > CSV_MAX_BYTES) {
      setError(new Error('Dosya 1 MB sınırını aşıyor; daha kısa bir dönem seçin.'));
      return;
    }
    const content = await file.text();
    const header = csvHeader(content);
    if (header.length < 2) {
      setError(
        new Error(
          "CSV'nin ilk satırı virgülle ayrılmış sütun adlarını içermeli (en az iki sütun).",
        ),
      );
      return;
    }
    const guess = guessMapping(header);
    setText(content);
    setColumns(header);
    setTimestamp(guess.timestamp);
    setMapping(guess.channels);
  }

  const mapped = CSV_CHANNELS.filter(([id]) => mapping[id]);
  async function submit(event: FormEvent) {
    event.preventDefault();
    if (busy || !writer || !assetReady || !text) return;
    const rows = Number(count);
    const seconds = Number(interval);
    if (!timestamp) return setError(new Error('Zaman damgası sütununu seçin.'));
    if (!mapped.length) return setError(new Error('En az bir kanalı bir CSV sütunuyla eşleyin.'));
    if (!Number.isSafeInteger(rows) || rows < 3 || rows > 600)
      return setError(new Error('İncelenecek satır sayısı 3 ile 600 arasında olmalı.'));
    if (!Number.isFinite(seconds) || seconds <= 0 || seconds > 3600)
      return setError(new Error('Örnekleme aralığı 0 ile 3600 saniye arasında olmalı.'));
    setBusy(true);
    setError(undefined);
    try {
      const record = await session.api.analyzeCsv({
        asset_id: assetId,
        csv: text,
        timestamp_column: timestamp,
        channels: Object.fromEntries(
          mapped.map(([id]) => [id, { column: mapping[id], unit: units[id] }]),
        ),
        expected_interval_s: seconds,
        count: rows,
      });
      if (mounted.current) window.location.hash = `/incidents/${record.result.incident_id}`;
    } catch (issue) {
      if (mounted.current) setError(issue);
    } finally {
      if (mounted.current) setBusy(false);
    }
  }

  return (
    <section className="card csv-upload" aria-labelledby="csv-title">
      <h2 id="csv-title">CSV dosyasından analiz</h2>
      <p className="muted">
        Tesisten dışa aktarılan ölçümleri yükleyin. Dosya, veri seti komutuyla aynı doğrulayıcıdan
        geçer; seçili ekipman ({assetId}) ve onun analiz ayarlarıyla incelenir.
      </p>
      <ul className="limits">
        <li>En fazla 1 MB, UTF-8, virgülle ayrılmış; ilk satır sütun adları.</li>
        <li>
          Zaman damgası ISO 8601 ve saat dilimiyle (örnek 2026-01-01T08:00:00+03:00); satırlar artan
          zamanda, aynı zaman tekrar etmez.
        </li>
        <li>Ondalık ayırıcı nokta (22.5). Boş hücre eksik ölçüm sayılır.</li>
        <li>Dosyanın tamamı denetlenir (en çok 100.000 satır); son 3–600 satır incelenir.</li>
        <li>
          Eşlenmeyen kanal "ölçülmüyor" sayılır. 11 kanalın hepsi yoksa fiziksel teşhis yapılmaz;
          rapor yalnız veri kalitesini ve kanal kapsamını gösterir.
        </li>
      </ul>
      {error !== undefined && <ErrorNotice error={error} />}
      <form onSubmit={submit}>
        <fieldset disabled={!writer || busy || !assetReady}>
          <label htmlFor="csv-file">CSV dosyası</label>
          <input
            id="csv-file"
            type="file"
            accept=".csv,text/csv"
            onChange={(event) => void choose(event.target.files?.[0])}
          />
          {columns.length > 0 && (
            <>
              <p className="hint">
                {fileName}: {columns.length} sütun okundu. Her kanal için bir sütun seçin.
              </p>
              <label htmlFor="csv-timestamp">Zaman damgası sütunu</label>
              <select
                id="csv-timestamp"
                value={timestamp}
                onChange={(event) => setTimestamp(event.target.value)}
              >
                <option value="">Seçin…</option>
                {columns.map((column) => (
                  <option key={column} value={column}>
                    {column}
                  </option>
                ))}
              </select>
              <table className="csv-mapping">
                <thead>
                  <tr>
                    <th>Kanal</th>
                    <th>CSV sütunu</th>
                    <th>Birim</th>
                  </tr>
                </thead>
                <tbody>
                  {CSV_CHANNELS.map(([id, name, list]) => (
                    <tr key={id}>
                      <th scope="row">{name}</th>
                      <td>
                        <select
                          aria-label={`${name} sütunu`}
                          value={mapping[id]}
                          onChange={(event) =>
                            setMapping((current) => ({ ...current, [id]: event.target.value }))
                          }
                        >
                          <option value="">Ölçülmüyor</option>
                          {columns.map((column) => (
                            <option key={column} value={column}>
                              {column}
                            </option>
                          ))}
                        </select>
                      </td>
                      <td>
                        <select
                          aria-label={`${name} birimi`}
                          value={units[id]}
                          disabled={!mapping[id]}
                          onChange={(event) =>
                            setUnits((current) => ({ ...current, [id]: event.target.value }))
                          }
                        >
                          {list.map((unit) => (
                            <option key={unit} value={unit}>
                              {UNIT_NAMES[unit]}
                            </option>
                          ))}
                        </select>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
              <p className="hint">
                {mapped.length}/11 kanal eşlendi
                {mapped.length < 11 && '; eksik kanallar ölçülmüyor sayılacak'}.
              </p>
              <div className="form-row">
                <div>
                  <label htmlFor="csv-interval">Örnekleme aralığı (sn)</label>
                  <input
                    id="csv-interval"
                    type="number"
                    min="1"
                    max="3600"
                    step="any"
                    value={interval}
                    onChange={(event) => setIntervalS(event.target.value)}
                  />
                </div>
                <div>
                  <label htmlFor="csv-count">İncelenecek son satır sayısı</label>
                  <input
                    id="csv-count"
                    type="number"
                    min="3"
                    max="600"
                    step="1"
                    value={count}
                    onChange={(event) => setCount(event.target.value)}
                  />
                </div>
              </div>
            </>
          )}
          <button className="primary wide" disabled={!writer || busy || !assetReady || !text}>
            {busy ? 'CSV doğrulanıyor ve analiz ediliyor…' : 'CSV dosyasını analiz et'}
          </button>
        </fieldset>
      </form>
    </section>
  );
}
