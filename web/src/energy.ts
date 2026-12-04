import type { Sample } from './api/types';

/**
 * Nameplate assumptions for the single-zone 10 kW synthetic unit. IT power is measured;
 * fan and compressor power are estimates: fan power follows the cube of fan speed and
 * the compressor draws the removed heat divided by its coefficient of performance.
 */
export const ENERGY_ASSUMPTIONS = { cop: 3, ratedFanKw: 0.75 } as const;

export type EnergySummary = {
  hours: number;
  itKwh: number;
  fanKwh: number;
  compressorKwh: number;
  coolingKwh: number;
  partialPue: number;
  earlyCoolingKw: number;
  lateCoolingKw: number;
};

type Power = { it: number; fan: number; compressor: number };

function power(sample: Sample): Power | undefined {
  const { it_load_kw: it, cooling_kw: cooling, fan_feedback_pct: fan } = sample;
  if (it == null || cooling == null || fan == null) return undefined;
  if (![it, cooling, fan].every(Number.isFinite)) return undefined;
  return {
    it,
    fan: ENERGY_ASSUMPTIONS.ratedFanKw * Math.max(0, fan / 100) ** 3,
    compressor: Math.max(0, cooling) / ENERGY_ASSUMPTIONS.cop,
  };
}

/** Trapezoidal energy over recorded intervals; gaps longer than 1.5 intervals are skipped. */
export function energySummary(samples: Sample[], interval = 1): EnergySummary | undefined {
  let it = 0;
  let fan = 0;
  let compressor = 0;
  let seconds = 0;
  const points: { t: number; p: Power }[] = [];
  for (const sample of samples) {
    const t = Date.parse(sample.timestamp) / 1000;
    const p = power(sample);
    if (Number.isFinite(t) && p) points.push({ t, p });
  }
  for (let index = 1; index < points.length; index += 1) {
    const before = points[index - 1]!;
    const after = points[index]!;
    const dt = after.t - before.t;
    if (dt <= 0 || dt > interval * 1.5) continue;
    seconds += dt;
    it += ((before.p.it + after.p.it) / 2) * dt;
    fan += ((before.p.fan + after.p.fan) / 2) * dt;
    compressor += ((before.p.compressor + after.p.compressor) / 2) * dt;
  }
  if (seconds <= 0 || it <= 0) return undefined;
  const third = Math.max(1, Math.floor(points.length / 3));
  const mean = (items: { p: Power }[]) =>
    items.reduce((sum, item) => sum + item.p.fan + item.p.compressor, 0) / items.length;
  return {
    hours: seconds / 3600,
    itKwh: it / 3600,
    fanKwh: fan / 3600,
    compressorKwh: compressor / 3600,
    coolingKwh: (fan + compressor) / 3600,
    partialPue: (it + fan + compressor) / it,
    earlyCoolingKw: mean(points.slice(0, third)),
    lateCoolingKw: mean(points.slice(-third)),
  };
}
