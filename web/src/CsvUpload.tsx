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
export const CSV_MAX_ANALYZED = 600;
const TIME_NAMES = ['timestamp', 'time', 'zaman', 'tarih', 'datetime', 'zaman_damgasi'];
type Delimiter = ',' | ';';
type Decimal = '.' | ',';
/** Zone the panel offers when the asset names none: the buyer's sites export Istanbul wall-clock time. */
export const DEFAULT_ZONE = 'Europe/Istanbul';

function firstLine(text: string) {
  return text.replace(/^\uFEFF/, '').split(/\r?\n/, 1)[0] ?? '';
}

/** Column names from the first CSV line; quotes and a byte-order mark are removed. */
export function csvHeader(text: string, delimiter: Delimiter = ',') {
  return firstLine(text)
    .split(delimiter)
    .map((name) => name.trim().replace(/^"(.*)"$/, '$1'))
    .filter(Boolean);
}

/** A Turkish spreadsheet saves semicolon-separated columns and decimal commas. */
export function detectFormat(text: string): { delimiter: Delimiter; decimal: Decimal } {
  const header = firstLine(text);
  const semicolons = header.split(';').length - 1;
  return semicolons > header.split(',').length - 1
    ? { delimiter: ';', decimal: ',' }
    : { delimiter: ',', decimal: '.' };
}

/** Data lines after the header; the server counts exactly and the record keeps its count. */
export function dataRows(text: string) {
  return text
    .split(/\r?\n/)
    .slice(1)
    .filter((line) => line.trim()).length;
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
  timezone,
}: {
  session: Session;
  assetId: string;
  assetReady: boolean;
  /** The selected asset's zone for offset-less timestamps, if its configuration names one. */
  timezone?: string | null;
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
  const [count, setCount] = useState(String(CSV_MAX_ANALYZED));
  const [delimiter, setDelimiter] = useState<Delimiter>(',');
  const [decimal, setDecimal] = useState<Decimal>('.');
  const [zone, setZone] = useState(timezone ?? DEFAULT_ZONE);
  useEffect(() => setZone(timezone ?? DEFAULT_ZONE), [timezone]);
  const zones = [...new Set([timezone ?? DEFAULT_ZONE, DEFAULT_ZONE, 'UTC'])];
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<unknown>();
  const mounted = useRef(true);
  useEffect(() => {
    mounted.current = true;
    return () => {
      mounted.current = false;
    };
  }, []);

  function readHeader(content: string, separator: Delimiter) {
    const header = csvHeader(content, separator);
    if (header.length < 2) {
      setError(
        new Error(
          "CSV'nin ilk satırı virgül veya noktalı virgülle ayrılmış sütun adlarını içermeli " +
            '(en az iki sütun).',
        ),
      );
      setColumns([]);
      return false;
    }
    const guess = guessMapping(header);
    setError(undefined);
    setColumns(header);
    setTimestamp(guess.timestamp);
    setMapping(guess.channels);
    return true;
  }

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
    const format = detectFormat(content);
    setDelimiter(format.delimiter);
    setDecimal(format.decimal);
    setText(content);
    readHeader(content, format.delimiter);
  }

  function chooseDelimiter(value: Delimiter) {
    setDelimiter(value);
    // The two separators cannot be the same character.
    setDecimal(value === ';' ? ',' : '.');
    if (text) readHeader(text, value);
  }

  const mapped = CSV_CHANNELS.filter(([id]) => mapping[id]);
  async function submit(event: FormEvent) {
    event.preventDefault();
    if (busy || !writer || !assetReady || !text || columns.length < 2) return;
    const rows = Number(count);
    const seconds = Number(interval);
    if (!timestamp) return setError(new Error('Zaman damgası sütununu seçin.'));
    if (!mapped.length) return setError(new Error('En az bir kanalı bir CSV sütunuyla eşleyin.'));
    if (!Number.isSafeInteger(rows) || rows < 3 || rows > CSV_MAX_ANALYZED)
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
        delimiter,
        decimal,
        timezone: zone || null,
        file_name: fileName || null,
      });
      if (mounted.current) window.location.hash = `/incidents/${record.result.incident_id}`;
    } catch (issue) {
      if (mounted.current) setError(issue);
    } finally {
      if (mounted.current) setBusy(false);
    }
  }

  const total = text ? dataRows(text) : 0;
  const analyzed = Math.min(total, Number(count) || 0);
  return (
    <section className="card csv-upload" aria-labelledby="csv-title">
      <h2 id="csv-title">CSV dosyasından analiz</h2>
      <p className="muted">
        Tesisten dışa aktarılan ölçümleri yükleyin. Dosya, veri seti komutuyla aynı doğrulayıcıdan
        geçer; seçili ekipman ({assetId}) ve onun analiz ayarlarıyla incelenir ve o ekipmanın kaydı
        olarak saklanır.
      </p>
      <ul className="limits">
        <li>
          En fazla 1 MB, UTF-8; sütunlar virgül ya da noktalı virgülle ayrılmış; ilk satır sütun
          adları.
        </li>
        <li>
          Zaman damgası ISO 8601 (örnek 2026-01-01T08:00:00+03:00). Ofseti olmayan zamanlar seçilen
          saat diliminde okunur. Satırlar artan zamanda, aynı zaman tekrar etmez. Son satırı sunucu
          saatinden 5 dakikadan fazla ileride olan dosya reddedilir; yılı ve saat dilimini kontrol
          edin.
        </li>
        <li>
          Ondalık ayırıcı nokta (22.5) ya da virgül (22,5); binlik ayırıcı kullanılmaz. Boş hücre
          eksik ölçüm sayılır.
        </li>
        <li>
          Dosyanın tamamı biçim için denetlenir (en çok 100.000 satır), ama analizde yalnız son
          3–600 satır incelenir. Daha eski satırlar teşhise girmez.
        </li>
        <li>
          Eşlenmeyen kanal "ölçülmüyor" sayılır. 11 kanalın hepsi yoksa fiziksel teşhis yapılmaz:
          ölçülen kanallarda artış, yüksek ya da çok düşük giriş sıcaklığı veya dönüş ile besleme
          arasında fark olmaması "neden belirlenemedi" diye bildirilir, neden adayı üretilmez; yoksa
          "ölçülen kanallarda belirti yok (kısmi kapsam)" denir. Küçük arızalar ölçülen kanallarda
          eşiğe ulaşmayabilir.
        </li>
        <li>
          60 saniyeden kısa ya da 30 satırdan az pencerede "belirti yok" denmez; sonuç "veri
          yetersiz" kalır. 12 saatten uzun pencerede de "belirti yok" denmez: kurallar pencerenin
          ilk ve son üçte birini karşılaştırır, günlerce süren bir pencerede kısa bir değişiklik
          ortalamada kaybolur. Değişmeyen giriş sıcaklığı da donmuş sensör olarak bildirilir.
        </li>
        <li>
          Belirti bulunmayan sonuçlar inceleme kuyruğuna girmez: olay otomatik kapatılır ve
          istenirse yeniden açılır. Aynı pencerenin sonraki bir analizi bulgu verirse olay
          kendiliğinden yeniden açılır.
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
          {text && (
            <div className="form-row">
              <div>
                <label htmlFor="csv-delimiter">Sütun ayırıcı</label>
                <select
                  id="csv-delimiter"
                  value={delimiter}
                  onChange={(event) => chooseDelimiter(event.target.value as Delimiter)}
                >
                  <option value=",">Virgül (,)</option>
                  <option value=";">Noktalı virgül (;)</option>
                </select>
              </div>
              <div>
                <label htmlFor="csv-decimal">Ondalık ayırıcı</label>
                <select
                  id="csv-decimal"
                  value={decimal}
                  onChange={(event) => setDecimal(event.target.value as Decimal)}
                >
                  <option value=".">Nokta (22.5)</option>
                  <option value="," disabled={delimiter === ','}>
                    Virgül (22,5)
                  </option>
                </select>
              </div>
              <div>
                <label htmlFor="csv-zone">Ofsetsiz zamanların saat dilimi</label>
                <select
                  id="csv-zone"
                  value={zone}
                  onChange={(event) => setZone(event.target.value)}
                >
                  {zones.map((name) => (
                    <option key={name} value={name}>
                      {name === timezone ? `${name} (ekipman ayarı)` : name}
                    </option>
                  ))}
                  <option value="">Yok: her zaman damgası ofset taşımalı</option>
                </select>
              </div>
            </div>
          )}
          {columns.length > 0 && (
            <>
              <p className="hint">
                {fileName}: {columns.length} sütun, {total.toLocaleString('tr-TR')} veri satırı
                okundu. Her kanal için bir sütun seçin.
              </p>
              {total > analyzed && (
                <p className="notice warn source-notice" role="status">
                  Dosyadaki {total.toLocaleString('tr-TR')} satırdan yalnız son{' '}
                  {analyzed.toLocaleString('tr-TR')} satır incelenecek. Önceki satırlar yalnız biçim
                  için denetlenir; dosyanın tamamını pencere pencere tarama bu sürümde yok.
                </p>
              )}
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
          <button
            className="primary wide"
            disabled={!writer || busy || !assetReady || !text || columns.length < 2}
          >
            {busy ? 'CSV doğrulanıyor ve analiz ediliyor…' : 'CSV dosyasını analiz et'}
          </button>
        </fieldset>
      </form>
    </section>
  );
}
