import type { CountryCode } from '../types/tax';

const inrFormatter = new Intl.NumberFormat('en-IN', {
  style: 'currency',
  currency: 'INR',
  maximumFractionDigits: 0,
});

const audFormatter = new Intl.NumberFormat('en-AU', {
  style: 'currency',
  currency: 'AUD',
  maximumFractionDigits: 0,
});

const usdFormatter = new Intl.NumberFormat('en-US', {
  style: 'currency',
  currency: 'USD',
  maximumFractionDigits: 0,
});

const inNumberFormatter = new Intl.NumberFormat('en-IN', {
  maximumFractionDigits: 0,
});

const auNumberFormatter = new Intl.NumberFormat('en-AU', {
  maximumFractionDigits: 0,
});

const usNumberFormatter = new Intl.NumberFormat('en-US', {
  maximumFractionDigits: 0,
});

export function formatMoney(amount: number | undefined | null, country: CountryCode = 'IN'): string {
  const safe = Number.isFinite(Number(amount)) ? Math.round(Number(amount)) : 0;
  if (country === 'AU') {
    const absFormatted = audFormatter.format(Math.abs(safe));
    const withPrefix = absFormatted.startsWith('A$') ? absFormatted : `A${absFormatted}`;
    return safe < 0 ? `-${withPrefix}` : withPrefix;
  }
  if (country === 'US') return usdFormatter.format(safe);
  return inrFormatter.format(safe);
}

export function formatNumber(amount: number | undefined | null, country: CountryCode = 'IN'): string {
  const safe = Number.isFinite(Number(amount)) ? Math.round(Number(amount)) : 0;
  if (country === 'AU') return auNumberFormatter.format(safe);
  if (country === 'US') return usNumberFormatter.format(safe);
  return inNumberFormatter.format(safe);
}

export function formatCompact(amount: number | undefined | null, country: CountryCode = 'IN'): string {
  const safe = Number.isFinite(Number(amount)) ? Number(amount) : 0;
  const abs = Math.abs(safe);
  const sign = safe < 0 ? '-' : '';
  if (country === 'AU') {
    if (abs >= 1_000_000) return `${sign}A$${(abs / 1_000_000).toFixed(2)}M`;
    if (abs >= 1_000) return `${sign}A$${(abs / 1_000).toFixed(1)}K`;
    return `${sign}A$${Math.round(abs)}`;
  }
  if (country === 'US') {
    if (abs >= 1_000_000) return `${sign}$${(abs / 1_000_000).toFixed(2)}M`;
    if (abs >= 1_000) return `${sign}$${(abs / 1_000).toFixed(1)}K`;
    return usdFormatter.format(safe);
  }
  if (abs >= 1_00_00_000) return `${sign}₹${(abs / 1_00_00_000).toFixed(2)} Cr`;
  if (abs >= 1_00_000) return `${sign}₹${(abs / 1_00_000).toFixed(2)} L`;
  return inrFormatter.format(safe);
}

export function currencySymbol(country: CountryCode = 'IN'): string {
  if (country === 'AU') return 'A$';
  if (country === 'US') return '$';
  return '₹';
}

export function clampNonNegative(val: number): number {
  if (!Number.isFinite(val) || val < 0) return 0;
  return Math.round(val);
}

export const CII_TABLE: Record<string, number> = {
  '2001-02': 100,
  '2004-05': 113,
  '2008-09': 137,
  '2010-11': 167,
  '2012-13': 200,
  '2014-15': 240,
  '2015-16': 254,
  '2016-17': 264,
  '2017-18': 272,
  '2018-19': 280,
  '2019-20': 289,
  '2020-21': 301,
  '2021-22': 317,
  '2022-23': 331,
  '2023-24': 348,
  '2024-25': 363,
  '2025-26': 376,
  '2026-27': 389,
};
