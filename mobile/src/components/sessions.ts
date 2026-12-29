import type { Check, Exercise, Session } from '../api';

export const same = (a: Check, b: Check) =>
  a.sessionId === b.sessionId && a.exerciseId === b.exerciseId;

/** What can be ticked off in a session: each exercise, or the session itself. */
export const checksIn = (session: Session): Check[] =>
  session.exercises.length
    ? session.exercises.map((e) => ({ sessionId: session.id, exerciseId: e.id }))
    : [{ sessionId: session.id, exerciseId: null }];

export function progress(session: Session, checks: Check[]) {
  const all = checksIn(session);
  return { done: all.filter((a) => checks.some((b) => same(a, b))).length, total: all.length };
}

export const amount = (e: Exercise) => `${e.sets} × ${e.reps ?? `${e.seconds} sec`}`;

export const weight = (e: Exercise) =>
  e.weight && `${e.weight.isEstimate ? 'about ' : ''}${e.weight.value} ${e.weight.unit}`;

export const about = (session: Session) => `${session.minutes} min, ${session.intensity} intensity`;
