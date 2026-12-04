import { useEffect, useId, useRef, useState } from 'react';
import type { Sample } from './api/types';
import { date, number } from './labels';
import { Empty } from './components';

type Metric =
  | 'inlet_c'
  | 'reference_inlet_c'
  | 'it_load_kw'
  | 'cooling_kw'
  | 'fan_command_pct'
  | 'fan_feedback_pct';
const chartKinds = {
  temperature: {
    fields: ['inlet_c', 'reference_inlet_c'],
    title: 'Sıcaklık seyri',
    names: ['Giriş', 'Referans'],
    unit: '°C',
    accessible: 'Kayıtlı giriş ve referans sıcaklığı',
  },
  power: {
    fields: ['it_load_kw', 'cooling_kw'],
    title: 'Yük ve soğutma',
    names: ['IT yükü', 'Soğutma'],
    unit: 'kW',
    accessible: 'Kayıtlı IT yükü ve soğutma gücü',
  },
  fan: {
    fields: ['fan_command_pct', 'fan_feedback_pct'],
    title: 'Fan tepkisi',
    names: ['Komut', 'Geri bildirim'],
    unit: '%',
    accessible: 'Kayıtlı fan komutu ve geri bildirimi',
  },
} as const;
export type ChartPoint = { x: number; y: number };
/** A vertical line at elapsed seconds from the first sample. */
export type ChartMarker = { at: number; label: string; kind: 'detected' | 'injected' };

/** Preserve missing observations and communication gaps; use real elapsed time. */
export function seriesSegments(samples: Sample[], field: Metric, interval = 1): ChartPoint[][] {
  const first = samples[0];
  if (!first) return [];
  const start = Date.parse(first.timestamp);
  if (!Number.isFinite(start)) return [];
  const segments: ChartPoint[][] = [];
  let segment: ChartPoint[] = [];
  let previous: number | undefined;
  for (const sample of samples) {
    const timestamp = Date.parse(sample.timestamp);
    const value = sample[field];
    if (
      value == null ||
      !Number.isFinite(value) ||
      !Number.isFinite(timestamp) ||
      (previous !== undefined && (timestamp - previous > interval * 1500 || timestamp <= previous))
    ) {
      if (segment.length) segments.push(segment);
      segment = [];
    }
    if (value != null && Number.isFinite(value) && Number.isFinite(timestamp))
      segment.push({ x: (timestamp - start) / 1000, y: value });
    previous = timestamp;
  }
  if (segment.length) segments.push(segment);
  return segments;
}

export function TelemetryChart({
  samples,
  interval = 1,
  kind = 'temperature',
  highlightedIds = [],
  markers = [],
}: {
  kind?: keyof typeof chartKinds;
  samples: Sample[];
  interval?: number;
  highlightedIds?: string[];
  markers?: ChartMarker[];
}) {
  const id = useId();
  const [selectedIndex, setSelectedIndex] = useState(0);
  const [hidden, setHidden] = useState<string[]>([]);
  const config = chartKinds[kind];
  const counts = new Map<string, number>();
  for (const sample of samples)
    counts.set(sample.sample_id, (counts.get(sample.sample_id) ?? 0) + 1);
  const wanted = new Set(highlightedIds);
  const highlighted = samples.filter(
    (sample) => wanted.has(sample.sample_id) && counts.get(sample.sample_id) === 1,
  );

  const container = useRef<HTMLElement>(null);
  const [width, setWidth] = useState(740);
  useEffect(() => {
    const resize = () => {
      const measured = container.current?.getBoundingClientRect().width;
      if (measured) setWidth(Math.max(240, measured));
    };
    resize();
    if (typeof ResizeObserver === 'undefined') return;
    const observer = new ResizeObserver(resize);
    if (container.current) observer.observe(container.current);
    return () => observer.disconnect();
  }, [samples]);
  const inlet = seriesSegments(samples, config.fields[0], interval);
  const reference = seriesSegments(samples, config.fields[1], interval);
  const points = [...inlet.flat(), ...reference.flat()];
  if (!points.length)
    return (
      <Empty>
        {kind === 'temperature'
          ? 'Gösterilebilecek sıcaklık ölçümü yok.'
          : `${config.title}: gösterilebilecek ölçüm yok.`}
      </Empty>
    );
  const selected = samples[Math.min(selectedIndex, samples.length - 1)]!;
  const min = Math.floor(Math.min(...points.map((point) => point.y)) - 1);
  const max = Math.ceil(Math.max(...points.map((point) => point.y)) + 1);
  const duration = Math.max(1, ...points.map((point) => point.x));
  const x = (value: number) => 48 + (value / duration) * (width - 78);
  const y = (value: number) => 220 - ((value - min) / (max - min)) * 180;
  return (
    <figure className={`chart chart-${kind}`} ref={container}>
      <div className="section-heading">
        <h3>{config.title}</h3>
        <div className="legend">
          {(['inlet', 'reference'] as const).map((name, index) => (
            <button
              key={name}
              className={`chart-toggle ${name}`}
              aria-pressed={!hidden.includes(name)}
              onClick={() =>
                setHidden((current) =>
                  current.includes(name)
                    ? current.filter((item) => item !== name)
                    : [...current, name],
                )
              }
            >
              {config.names[index]}
            </button>
          ))}
        </div>
      </div>
      <svg viewBox={`0 0 ${width} 265`} role="img" aria-labelledby={`${id}-title ${id}-desc`}>
        <title id={`${id}-title`}>{config.accessible}</title>
        <desc id={`${id}-desc`}>
          Yatay eksen gerçek geçen saniye, dikey eksen {config.unit}. Eksik değerlerde ve zaman
          boşluklarında çizgi kesilir. Tüm ölçümler olay ayrıntısındaki telemetri tablosunda
          bulunur.
        </desc>
        {[0, 1, 2, 3, 4].map((index) => {
          const value = min + ((max - min) * index) / 4;
          return (
            <g key={index}>
              <line className="grid-line" x1="48" x2={width - 30} y1={y(value)} y2={y(value)} />
              <text x="38" y={y(value) + 4} textAnchor="end">
                {number(value, 1)}
              </text>
            </g>
          );
        })}
        {[0, 0.25, 0.5, 0.75, 1].map((fraction) => (
          <text key={fraction} x={x(duration * fraction)} y="244" textAnchor="middle">
            {number(duration * fraction, 0)} sn
          </text>
        ))}
        <text x="15" y="22">
          {config.unit}
        </text>
        {(
          [
            ['inlet', inlet],
            ['reference', reference],
          ] as const
        ).map(([name, segments]) =>
          segments.map((segment, index) => (
            <g
              key={`${name}-${index}`}
              className={`series ${name}`}
              visibility={hidden.includes(name) ? 'hidden' : undefined}
            >
              {segment.length > 1 ? (
                <path
                  d={segment
                    .map(
                      (point, pointIndex) =>
                        `${pointIndex ? 'L' : 'M'}${x(point.x).toFixed(2)} ${y(point.y).toFixed(2)}`,
                    )
                    .join(' ')}
                />
              ) : (
                segment[0] && <circle cx={x(segment[0].x)} cy={y(segment[0].y)} r="3" />
              )}
            </g>
          )),
        )}
        {markers.map((marker, index) => {
          if (!Number.isFinite(marker.at) || marker.at < 0 || marker.at > duration) return null;
          const position = x(marker.at);
          const right = position > width * 0.6;
          return (
            <g key={`${marker.kind}-${index}`} className={`chart-marker ${marker.kind}`}>
              <line x1={position} x2={position} y1="30" y2="222" />
              <text
                x={right ? position - 6 : position + 6}
                y={marker.kind === 'detected' ? 38 : 54}
                textAnchor={right ? 'end' : 'start'}
              >
                {marker.label}
              </text>
            </g>
          );
        })}
        {highlighted.flatMap((sample) =>
          config.fields.map((field, index) => {
            const value = sample[field];
            const elapsed =
              (Date.parse(sample.timestamp) - Date.parse(samples[0]!.timestamp)) / 1000;
            if (
              value == null ||
              !Number.isFinite(value) ||
              !Number.isFinite(elapsed) ||
              hidden.includes(index ? 'reference' : 'inlet')
            )
              return null;
            return (
              <circle
                key={`${sample.sample_id}-${field}`}
                className="evidence-marker"
                cx={x(elapsed)}
                cy={y(value)}
                r="5"
                data-sample-id={sample.sample_id}
              >
                <title>
                  {sample.sample_id} · {config.names[index]}: {number(value)} {config.unit}
                </title>
              </circle>
            );
          }),
        )}
      </svg>
      <div className="chart-inspector">
        <label htmlFor={`${id}-sample`}>
          Ölçüm seç <span className="mono">{date(selected.timestamp)}</span>
        </label>
        <input
          id={`${id}-sample`}
          aria-label={`${config.title} ölçüm seçimi`}
          type="range"
          min={0}
          max={samples.length - 1}
          value={Math.min(selectedIndex, samples.length - 1)}
          onChange={(event) => setSelectedIndex(Number(event.target.value))}
        />
        <output>
          {config.names[0]}: {number(selected[config.fields[0]])} {config.unit} · {config.names[1]}:{' '}
          {number(selected[config.fields[1]])} {config.unit}
        </output>
      </div>
      <figcaption>
        Kayıtlı pencere · {config.unit} · Eksik ölçümler ve zaman boşlukları birleştirilmez.
        {markers.some((marker) => marker.kind === 'detected') &&
          ' Düz dikey çizgi, telemetriden tahmin edilen değişim anıdır.'}
        {markers.some((marker) => marker.kind === 'injected') &&
          ' Kesikli çizgi, sentetik senaryonun arızayı başlattığı andır.'}
        {highlightedIds.length > 0 &&
          ' Halkalar seçili kanıtın tekil ölçüm referanslarını gösterir; eksik kanal değerleri işaretlenmez.'}
      </figcaption>
    </figure>
  );
}

export function TemperatureChart(props: {
  samples: Sample[];
  interval?: number;
  markers?: ChartMarker[];
}) {
  return <TelemetryChart {...props} kind="temperature" />;
}

export function Telemetry({
  samples,
  interval,
  markers,
}: {
  samples: Sample[];
  interval?: number;
  markers?: ChartMarker[];
}) {
  return (
    <>
      <div className="telemetry-charts">
        <TemperatureChart samples={samples} interval={interval} markers={markers} />
        <TelemetryChart samples={samples} interval={interval} kind="power" markers={markers} />
        <TelemetryChart samples={samples} interval={interval} kind="fan" markers={markers} />
      </div>
      <h3>Ölçüm tablosu</h3>
      <p className="muted">{samples.length} örnek · “—” eksik gözlem anlamına gelir.</p>
      <div
        className="table-scroll sample-table"
        tabIndex={0}
        role="region"
        aria-label="Kaydırılabilir telemetri tablosu"
      >
        <table>
          <thead>
            <tr>
              <th>Zaman</th>
              <th>Giriş °C</th>
              <th>Referans °C</th>
              <th>Dönüş °C</th>
              <th>Üfleme °C</th>
              <th>Ortam °C</th>
              <th>Nem %</th>
              <th>Fan komut %</th>
              <th>Fan geri bildirim %</th>
              <th>Debi m³/sn</th>
              <th>IT yükü kW</th>
              <th>Soğutma kW</th>
            </tr>
          </thead>
          <tbody>
            {samples.map((sample, index) => (
              <tr key={`${sample.sample_id}-${index}`}>
                <td>
                  <time dateTime={sample.timestamp}>{date(sample.timestamp)}</time>
                  <small className="mono">{sample.sample_id}</small>
                </td>
                {(
                  [
                    'inlet_c',
                    'reference_inlet_c',
                    'return_c',
                    'supply_c',
                    'ambient_c',
                    'humidity_pct',
                    'fan_command_pct',
                    'fan_feedback_pct',
                    'airflow_m3s',
                    'it_load_kw',
                    'cooling_kw',
                  ] as const
                ).map((field) => (
                  <td key={field}>{number(sample[field])}</td>
                ))}
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </>
  );
}
