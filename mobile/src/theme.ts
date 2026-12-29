import type { SessionType } from './api';

export const colors = {
  ink: '#22252E',
  quiet: '#5F6675', // secondary text
  steel: '#C3C8D2', // the bar, outlines
  fog: '#F0F2F5', // raised areas
  white: '#FFFFFF',
  red: '#D7263D',
  blue: '#1F5FBF',
  yellow: '#F2B705',
  green: '#2E8B57',
};

/** Headings. Everything else uses the phone's own font. */
export const display = 'BarlowSemiCondensed-SemiBold';

/** Kinds of training share the four colours of gym weight plates. */
export const plateColor: Record<SessionType, string> = {
  strength: colors.red,
  cardio: colors.blue,
  hiit: colors.blue,
  dance: colors.yellow,
  sports: colors.yellow,
  yoga: colors.green,
  pilates: colors.green,
  walking: colors.green,
  mobility: colors.green,
};
