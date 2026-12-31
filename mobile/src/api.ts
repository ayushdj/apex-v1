/** Everything the app asks the server. The types match backend/coach/app/models. */

const URL = process.env.EXPO_PUBLIC_API_URL;

export type SessionType =
  | 'strength'
  | 'cardio'
  | 'hiit'
  | 'dance'
  | 'sports'
  | 'yoga'
  | 'pilates'
  | 'walking'
  | 'mobility';

export type Exercise = {
  id: string;
  name: string;
  sets: number;
  reps: number | null;
  seconds: number | null;
  weight: { value: number; unit: 'lb' | 'kg'; isEstimate: boolean } | null;
  notes: string | null;
};

export type Session = {
  id: string;
  type: SessionType;
  title: string;
  minutes: number;
  intensity: 'low' | 'medium' | 'high';
  exercises: Exercise[];
};

export type Day = { date: string; sessions: Session[] };

export type Plan = {
  _id: string;
  weekStart: string;
  summary: string;
  days: Day[];
  status: 'draft' | 'active' | 'replaced';
};

export type Check = { sessionId: string; exerciseId: string | null };
export type PlannedWeek = { plan: Plan; checks: Check[] };

export type Message = {
  id: string;
  role: 'user' | 'assistant';
  text: string;
  plan: Plan | null;
  createdAt: string;
};
export type History = { messages: Message[]; hasMore: boolean; answering: boolean };

export type Me = {
  name: string;
  email: string;
  aiConsent: boolean; // messages and details may go to the AI service
  weeklyPlans: boolean; // the coach drafts their next week every Sunday
  contactEmail: string;
};
export type ReportReason = 'unsafe' | 'wrong' | 'offensive' | 'other';

export const privacyPolicy = `${URL}/privacy`;

/** Its message can be shown to the user. The status is 0 if there was no answer. */
export class ApiError extends Error {
  constructor(
    readonly status: number,
    message: string,
  ) {
    super(message);
  }
}

async function request<T>(
  method: string,
  path: string,
  token: string | null,
  body?: object,
): Promise<T> {
  let res: Response;
  try {
    res = await fetch(URL + path, {
      method,
      headers: {
        ...(token && { Authorization: `Bearer ${token}` }),
        ...(body && { 'Content-Type': 'application/json' }),
      },
      body: body && JSON.stringify(body),
    });
  } catch {
    throw new ApiError(0, "Can't reach Apex. Check your connection and try again.");
  }
  if (res.status === 204) return undefined as T;
  const answer = await res.json().catch(() => null);
  if (!res.ok || answer === null) {
    const detail = answer?.detail;
    throw new ApiError(
      res.status,
      typeof detail === 'string' ? detail : 'Something went wrong. Please try again.',
    );
  }
  return answer;
}

export const signIn = (idToken: string) =>
  request<{ token: string }>('POST', '/auth/google', null, { idToken });

/** The calls that need a signed-in user. */
export function connect(token: string) {
  const check = ({ sessionId, exerciseId }: Check) =>
    `/checks/${sessionId}` + (exerciseId ? `?exerciseId=${exerciseId}` : '');
  return {
    signOut: () => request<void>('POST', '/auth/sign-out', token),
    me: () => request<Me>('GET', '/me', token),
    deleteAccount: () => request<void>('DELETE', '/me', token),
    allowAi: (allowed: boolean) =>
      request<void>(allowed ? 'PUT' : 'DELETE', '/me/ai-consent', token),
    setWeeklyPlans: (on: boolean) =>
      request<void>(on ? 'PUT' : 'DELETE', '/me/weekly-plans', token),
    report: (messageId: string, reason: ReportReason) =>
      request<void>('POST', '/reports', token, { messageId, reason }),
    history: (before?: string) =>
      request<History>(
        'GET',
        '/chat' + (before ? `?before=${encodeURIComponent(before)}` : ''),
        token,
      ),
    send: (text: string) =>
      request<unknown>('POST', '/chat', token, {
        text,
        timezone: Intl.DateTimeFormat().resolvedOptions().timeZone,
      }),
    plans: (today: string) => request<PlannedWeek[]>('GET', `/plans?today=${today}`, token),
    check: (c: Check) => request<void>('PUT', check(c), token),
    uncheck: (c: Check) => request<void>('DELETE', check(c), token),
  };
}

export type Api = ReturnType<typeof connect>;
