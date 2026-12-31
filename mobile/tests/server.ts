/** A small stand-in for the backend. It answers the app's requests from memory. */

import type { Check, Exercise, Message, Plan, PlannedWeek, Session } from '../src/api';
import { addDays } from '../src/dates';

type Person = {
  name: string;
  messages: Message[];
  weeks: PlannedWeek[];
  answering: boolean;
  aiConsent: boolean;
  weeklyPlans: boolean;
  reports: { messageId: string; reason: string }[];
};

const person = (name: string): Person => ({
  name,
  messages: [],
  weeks: [],
  answering: false,
  aiConsent: true,
  weeklyPlans: true,
  reports: [],
});

export class Server {
  people: Record<string, Person> = { ada: person('Ada'), bob: person('Bob') };
  requests: string[] = []; // in the order they were handled, such as "PUT /checks/1"
  nextDelay = 0; // how long the next request takes, in milliseconds
  down = false; // can't be reached
  expired = false; // logins no longer work
  /** What sending a message does. Tests replace it. */
  onSend: (person: Person, text: string) => void = (p, text) => {
    this.say(p, 'user', text);
    this.say(p, 'assistant', `You said: ${text}`);
  };

  private clock = Date.parse('2026-12-01T00:00:00Z');

  say(p: Person, role: Message['role'], text: string, plan: Plan | null = null) {
    this.clock += 1000;
    const createdAt = new Date(this.clock).toISOString();
    p.messages.push({ id: String(this.clock), role, text, plan, createdAt });
  }

  fetch = async (url: string, init: RequestInit) => {
    const path = url.replace('http://server', '');
    const delay = this.nextDelay;
    this.nextDelay = 0;
    if (delay) await new Promise((done) => setTimeout(done, delay));
    this.requests.push(`${init.method} ${path}`);
    if (this.down) throw new TypeError('Network request failed');
    const headers = init.headers as Record<string, string>;
    const [status, body] = this.answer(
      `${init.method} ${path.split('?')[0]}`,
      new URLSearchParams(path.split('?')[1]),
      headers.Authorization?.replace('Bearer ', ''),
      init.body ? JSON.parse(init.body as string) : {},
    );
    return { ok: status < 400, status, json: async () => JSON.parse(JSON.stringify(body)) };
  };

  private answer(
    call: string,
    query: URLSearchParams,
    token: string | undefined,
    body: { idToken?: string; text?: string; messageId?: string; reason?: string },
  ): [number, unknown] {
    if (call === 'POST /auth/google') {
      const found = this.people[body.idToken!];
      return found
        ? [200, { token: body.idToken, name: found.name, email: 'x@example.com' }]
        : [401, { detail: "Google sign-in didn't work. Please try again." }];
    }
    const me = token && !this.expired ? this.people[token] : undefined;
    if (!me) return [401, { detail: 'Please sign in.' }];

    if (call === 'GET /me') {
      return [
        200,
        {
          name: me.name,
          email: `${token}@example.com`,
          aiConsent: me.aiConsent,
          weeklyPlans: me.weeklyPlans,
          contactEmail: 'help@example.com',
        },
      ];
    }
    if (call === 'DELETE /me') {
      delete this.people[token!];
      return [204, null];
    }
    if (call.endsWith('/me/ai-consent')) {
      me.aiConsent = call.startsWith('PUT');
      return [204, null];
    }
    if (call.endsWith('/me/weekly-plans')) {
      me.weeklyPlans = call.startsWith('PUT');
      return [204, null];
    }
    if (call === 'POST /reports') {
      me.reports.push({ messageId: body.messageId!, reason: body.reason! });
      return [204, null];
    }
    if (call === 'POST /auth/sign-out') return [204, null];
    if (call === 'GET /plans') return [200, me.weeks];
    if (call === 'GET /chat') {
      const before = query.get('before');
      const found = me.messages.filter((m) => !before || m.createdAt < before);
      const page = found.slice(-5);
      return [
        200,
        { messages: page, hasMore: found.length > page.length, answering: me.answering },
      ];
    }
    if (call === 'POST /chat') {
      if (!me.aiConsent) return [403, { detail: 'Allow AI coaching first.' }];
      this.onSend(me, body.text!);
      return [200, {}];
    }
    const sessionId = call.split('/checks/')[1];
    const week = me.weeks.find((w) =>
      w.plan.days.some((d) => d.sessions.some((x) => x.id === sessionId)),
    );
    if (!week) return [404, { detail: "That session isn't in your current plan." }];
    const check: Check = { sessionId, exerciseId: query.get('exerciseId') };
    week.checks = week.checks.filter(
      (c) => c.sessionId !== check.sessionId || c.exerciseId !== check.exerciseId,
    );
    if (call.startsWith('PUT')) week.checks.push(check);
    return [204, null];
  }
}

const exercise = (id: string, name: string, more: Partial<Exercise> = {}): Exercise => ({
  id,
  name,
  sets: 3,
  reps: 8,
  seconds: null,
  weight: null,
  notes: null,
  ...more,
});

/** Lifting on the first day and dance on the third. */
export function makePlan(weekStart: string, status: Plan['status'] = 'active'): Plan {
  const lifting: Session = {
    id: `lift-${weekStart}`,
    type: 'strength',
    title: 'Upper body',
    minutes: 50,
    intensity: 'medium',
    exercises: [
      exercise('press', 'Chest press', { weight: { value: 40, unit: 'lb', isEstimate: true } }),
      exercise('plank', 'Plank', { reps: null, seconds: 30 }),
    ],
  };
  const dance: Session = {
    id: `dance-${weekStart}`,
    type: 'dance',
    title: 'Dance class',
    minutes: 90,
    intensity: 'high',
    exercises: [],
  };
  const days = [0, 1, 2, 3, 4, 5, 6].map((i) => ({
    date: addDays(weekStart, i),
    sessions: i === 0 ? [lifting] : i === 2 ? [dance] : [],
  }));
  return { _id: `plan-${weekStart}`, weekStart, summary: 'Lifting around dance', days, status };
}
