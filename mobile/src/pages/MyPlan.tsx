import { SymbolView } from 'expo-symbols';
import { useCallback, useEffect, useRef, useState } from 'react';
import {
  ActivityIndicator,
  Pressable,
  RefreshControl,
  ScrollView,
  StyleSheet,
  Text,
  View,
} from 'react-native';

import type { Api, ApiError, Check, Day, PlannedWeek, Session } from '../api';
import { Button } from '../components/Button';
import { CheckRow } from '../components/CheckRow';
import { ExerciseText } from '../components/ExerciseText';
import { Header } from '../components/Header';
import { WeekBar } from '../components/WeekBar';
import { about, amount, checksIn, progress, same } from '../components/sessions';
import { monthDay, today as getToday, weekName, weekday } from '../dates';
import { colors, display, plateColor } from '../theme';

type Props = {
  api: Api;
  onAccount: () => void;
  onChat: () => void;
  onError: (error: ApiError) => string; // what to show
  refresh: number; // changes when the page is opened or the app comes back
};

export function MyPlan({ api, onAccount, onChat, onError, refresh }: Props) {
  const [weeks, setWeeks] = useState<PlannedWeek[] | null>(null);
  // A week's first day, and the day it was chosen, since weeks get new names over time.
  const [chosen, setChosen] = useState<{ week: string; on: string } | null>(null);
  const [today, setToday] = useState(getToday);
  const [pulled, setPulled] = useState(false);
  const [error, setError] = useState('');
  // Requests run one at a time, so quick taps can't reach the server out of order.
  const queue = useRef<Promise<unknown>>(Promise.resolve());

  const load = useCallback(() => {
    const job = queue.current.then(async () => {
      const now = getToday();
      try {
        const found = await api.plans(now);
        setToday(now);
        setWeeks(found);
        setError('');
      } catch (e) {
        setError(onError(e as ApiError));
      }
    });
    queue.current = job;
    return job;
  }, [api, onError]);

  useEffect(() => {
    load();
  }, [load, refresh]);

  const isOver = (w: PlannedWeek) => w.plan.days[6].date < today;
  const week =
    (chosen?.on === today && weeks?.find((w) => w.plan.weekStart === chosen.week)) ||
    (weeks?.find((w) => !isOver(w)) ?? weeks?.at(-1));

  function toggle(check: Check) {
    if (!week) return;
    const planId = week.plan._id;
    const wasDone = week.checks.some((c) => same(c, check));
    const show = (done: boolean) =>
      setWeeks((all) =>
        (all ?? []).map((w) => {
          if (w.plan._id !== planId) return w;
          const others = w.checks.filter((c) => !same(c, check));
          return { ...w, checks: done ? [...others, check] : others };
        }),
      );
    setError('');
    show(!wasDone); // right away, and undone below if it can't be saved
    queue.current = queue.current.then(async () => {
      try {
        await (wasDone ? api.uncheck(check) : api.check(check));
      } catch (e) {
        show(wasDone);
        setError(onError(e as ApiError));
        await api.plans(getToday()).then(setWeeks, () => {}); // the plan may have changed
      }
    });
  }

  if (!weeks || !week) {
    return (
      <View style={[s.page, { flex: 1 }]}>
        <Header title="My Plan" onAccount={onAccount} />
        <View style={s.empty}>
          {error ? (
            <>
              <Text accessibilityRole="alert" style={s.error}>
                {error}
              </Text>
              <Button quiet title="Try again" onPress={load} />
            </>
          ) : weeks ? (
            <>
              <Text style={s.heading}>No plan yet</Text>
              <Text style={s.quiet}>
                Tell your coach about your week. Once you save a plan, it shows up here.
              </Text>
              <Button title="Go to Chat" onPress={onChat} />
            </>
          ) : (
            <ActivityIndicator color={colors.ink} />
          )}
        </View>
      </View>
    );
  }

  const { plan, checks } = week;
  const current = plan.days.find((d) => d.date === today);
  const later = plan.days.filter((d) => d.date > today);
  const earlier = plan.days.filter((d) => d.date < today && d.sessions.length > 0);
  const next = later.find((d) => d.sessions.length > 0);

  return (
    <ScrollView
      contentContainerStyle={s.page}
      refreshControl={
        <RefreshControl
          refreshing={pulled}
          onRefresh={async () => {
            setPulled(true);
            await load();
            setPulled(false);
          }}
        />
      }
    >
      <Header
        title={current ? weekday(today) : weekName(plan.weekStart)}
        detail={
          current
            ? monthDay(today, 'long')
            : `${monthDay(plan.days[0].date)} to ${monthDay(plan.days[6].date)}`
        }
        onAccount={onAccount}
      />

      {weeks.length > 1 && (
        <View style={s.weeks}>
          {weeks.map((w) => {
            const selected = w === week;
            return (
              <Pressable
                key={w.plan._id}
                accessibilityRole="button"
                accessibilityState={{ selected }}
                onPress={() => setChosen({ week: w.plan.weekStart, on: today })}
                style={[s.week, selected && { backgroundColor: colors.ink }]}
              >
                <Text style={[s.weekText, selected && { color: colors.white }]}>
                  {weekName(w.plan.weekStart)}
                </Text>
              </Pressable>
            );
          })}
        </View>
      )}

      {weeks.every(isOver) && (
        <View style={{ gap: 14 }}>
          <Text style={s.heading}>No plan for this week yet</Text>
          <Text style={s.quiet}>
            Tick off anything you did last week, then ask your coach for the next one.
          </Text>
          <Button title="Go to Chat" onPress={onChat} />
        </View>
      )}

      <WeekBar plan={plan} checks={checks} today={today} />

      {!!error && (
        <Text accessibilityRole="alert" style={s.error}>
          {error}
        </Text>
      )}

      {current && (
        <View style={{ gap: 20 }}>
          {current.sessions.map((x) => (
            <SessionBlock key={x.id} session={x} checks={checks} onToggle={toggle} open />
          ))}
          {current.sessions.length === 0 && (
            <View style={{ gap: 4 }}>
              <Text style={s.heading}>Rest day</Text>
              <Text style={s.quiet}>
                {next
                  ? `Next up: ${next.sessions[0].title} on ${weekday(next.date)}.`
                  : 'Nothing else is planned this week.'}
              </Text>
            </View>
          )}
        </View>
      )}

      {later.length > 0 && (
        <Days
          title={current ? 'Rest of the week' : undefined}
          days={later}
          checks={checks}
          onToggle={toggle}
        />
      )}
      {earlier.length > 0 && (
        <Days
          title={current ? 'Earlier this week' : undefined}
          days={earlier}
          checks={checks}
          onToggle={toggle}
        />
      )}
    </ScrollView>
  );
}

type Checks = { checks: Check[]; onToggle: (check: Check) => void };

function Days({ title, days, checks, onToggle }: { title?: string; days: Day[] } & Checks) {
  return (
    <View style={{ gap: 4 }}>
      {title && (
        <Text accessibilityRole="header" style={s.heading}>
          {title}
        </Text>
      )}
      {days.map((day) => (
        <View key={day.date} style={s.day}>
          <Text style={s.dayName}>
            {weekday(day.date)}
            <Text style={s.quiet}>{`  ${monthDay(day.date)}`}</Text>
          </Text>
          {day.sessions.length === 0 && <Text style={s.quiet}>Rest</Text>}
          {day.sessions.map((x) => (
            <SessionBlock key={x.id} session={x} checks={checks} onToggle={onToggle} />
          ))}
        </View>
      ))}
    </View>
  );
}

/** A session with its exercises, which stay folded away except for today's. */
function SessionBlock({
  session,
  checks,
  onToggle,
  open = false,
}: { session: Session; open?: boolean } & Checks) {
  const [shown, setShown] = useState(open);
  const { done, total } = progress(session, checks);
  const color = plateColor[session.type];
  const all = checksIn(session);
  const isDone = (check: Check) => checks.some((c) => same(c, check));
  const title = <Text style={open ? s.heading : s.session}>{session.title}</Text>;

  if (!session.exercises.length) {
    return (
      <CheckRow
        label={`${session.title}, ${about(session)}`}
        checked={done === total}
        color={color}
        onToggle={() => onToggle(all[0])}
      >
        {title}
        <Text style={s.quiet}>{about(session)}</Text>
      </CheckRow>
    );
  }
  return (
    <View>
      <Pressable
        accessibilityRole="button"
        accessibilityState={{ expanded: shown }}
        onPress={() => setShown(!shown)}
        style={s.sessionTop}
      >
        <View style={{ flex: 1 }}>
          {title}
          <Text style={s.quiet}>
            {about(session)}. {done === total ? 'All done.' : `${done} of ${total} done.`}
          </Text>
        </View>
        <SymbolView
          name={shown ? 'chevron.up' : 'chevron.down'}
          size={16}
          tintColor={colors.quiet}
        />
      </Pressable>
      {shown &&
        session.exercises.map((e, i) => (
          <CheckRow
            key={e.id}
            label={`${amount(e)} ${e.name}`}
            checked={isDone(all[i])}
            color={color}
            onToggle={() => onToggle(all[i])}
          >
            <ExerciseText exercise={e} />
          </CheckRow>
        ))}
    </View>
  );
}

const s = StyleSheet.create({
  page: { paddingHorizontal: 20, paddingTop: 8, paddingBottom: 32, gap: 24 },
  empty: { flex: 1, justifyContent: 'center', gap: 14 },
  heading: { fontFamily: display, fontSize: 26, lineHeight: 31, color: colors.ink },
  quiet: { fontSize: 15, lineHeight: 21, color: colors.quiet, fontWeight: '400' },
  error: { fontSize: 16, color: colors.red },
  weeks: { flexDirection: 'row', flexWrap: 'wrap', gap: 8 },
  week: {
    minHeight: 40,
    paddingHorizontal: 16,
    borderRadius: 10,
    justifyContent: 'center',
    backgroundColor: colors.fog,
  },
  weekText: { fontSize: 15, fontWeight: '600', color: colors.ink },
  day: {
    gap: 4,
    paddingVertical: 14,
    borderBottomWidth: StyleSheet.hairlineWidth,
    borderBottomColor: colors.steel,
  },
  dayName: { fontSize: 15, fontWeight: '600', color: colors.ink },
  session: { fontSize: 17, color: colors.ink },
  sessionTop: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: 12,
    minHeight: 44,
    paddingVertical: 4,
  },
});
