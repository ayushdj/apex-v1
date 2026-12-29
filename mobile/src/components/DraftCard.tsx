import { useState } from 'react';
import { Pressable, StyleSheet, Text, View } from 'react-native';

import type { Plan } from '../api';
import { monthDay, weekday } from '../dates';
import { colors, display } from '../theme';
import { Button } from './Button';
import { ExerciseText } from './ExerciseText';
import { WeekBar } from './WeekBar';
import { about } from './sessions';

const STATUS = {
  draft: 'Draft, not saved yet',
  active: 'Saved',
  replaced: 'Replaced by a newer plan',
};

type Props = {
  plan: Plan;
  waiting: boolean; // it can be approved now
  onApprove: () => void;
  onSeePlan: () => void;
};

/** A plan the coach drafted, shown in the chat. */
export function DraftCard({ plan, waiting, onApprove, onSeePlan }: Props) {
  const [opened, setOpened] = useState<boolean | null>(null);
  const open = opened ?? waiting; // open while it needs a decision
  return (
    <View style={s.card}>
      <Pressable
        accessibilityRole="button"
        accessibilityState={{ expanded: open }}
        accessibilityHint={open ? 'Hides the workouts' : 'Shows the workouts'}
        onPress={() => setOpened(!open)}
      >
        <Text style={s.title}>Week of {monthDay(plan.weekStart)}</Text>
        <Text style={s.quiet}>{STATUS[plan.status]}</Text>
      </Pressable>
      <WeekBar plan={plan} />
      {open ? (
        plan.days.map((day) => (
          <View key={day.date} style={s.day}>
            <Text style={s.weekday}>{weekday(day.date)}</Text>
            {day.sessions.length === 0 && <Text style={s.quiet}>Rest</Text>}
            {day.sessions.map((x) => (
              <View key={x.id} style={{ gap: 4 }}>
                <Text style={s.session}>{x.title}</Text>
                <Text style={s.quiet}>{about(x)}</Text>
                {x.exercises.map((e) => (
                  <ExerciseText key={e.id} exercise={e} />
                ))}
              </View>
            ))}
          </View>
        ))
      ) : (
        <Button quiet title="Show workouts" onPress={() => setOpened(true)} />
      )}
      {waiting && (
        <View style={{ gap: 10 }}>
          <Button title="Save this plan" onPress={onApprove} />
          <Text style={[s.quiet, { textAlign: 'center' }]}>Or type what to change.</Text>
        </View>
      )}
      {plan.status === 'active' && <Button title="Open My Plan" onPress={onSeePlan} />}
    </View>
  );
}

const s = StyleSheet.create({
  card: { backgroundColor: colors.fog, borderRadius: 14, padding: 18, gap: 18 },
  title: { fontFamily: display, fontSize: 26, color: colors.ink },
  quiet: { fontSize: 15, color: colors.quiet },
  day: { gap: 6 },
  weekday: { fontFamily: display, fontSize: 20, color: colors.ink },
  session: { fontSize: 17, fontWeight: '600', color: colors.ink },
});
