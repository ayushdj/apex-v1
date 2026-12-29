import { StyleSheet, Text, View } from 'react-native';

import type { Check, Plan, Session } from '../api';
import { weekday } from '../dates';
import { colors, plateColor } from '../theme';
import { progress } from './sessions';

const HEIGHT = 84;

/** The week as a loaded barbell: a plate per session, taller when it lasts longer.
 *  With check marks, plates fill up as the session gets done. */
export function WeekBar({ plan, checks, today }: { plan: Plan; checks?: Check[]; today?: string }) {
  const described = plan.days
    .map((d) => `${weekday(d.date)}: ${d.sessions.map((x) => x.title).join(', ') || 'rest'}`)
    .join('. ');
  return (
    <View accessible accessibilityRole="image" accessibilityLabel={described}>
      <View style={s.plates}>
        <View style={s.bar} />
        {plan.days.map((day) => (
          <View key={day.date} style={s.day}>
            {day.sessions.map((x) => (
              <Plate key={x.id} session={x} checks={checks} />
            ))}
          </View>
        ))}
      </View>
      <View style={s.names}>
        {plan.days.map((day) => (
          <View key={day.date} style={s.day}>
            <Text
              maxFontSizeMultiplier={1.3}
              style={[s.name, day.date === today && s.today]}
            >
              {weekday(day.date).slice(0, 3)}
            </Text>
          </View>
        ))}
      </View>
    </View>
  );
}

function Plate({ session, checks }: { session: Session; checks?: Check[] }) {
  const color = plateColor[session.type];
  const height = Math.max(0.28, Math.min(1, session.minutes / 90)) * HEIGHT;
  const { done, total } = checks ? progress(session, checks) : { done: 1, total: 1 };
  return (
    <View style={[s.plate, { height }]}>
      <View style={[StyleSheet.absoluteFill, { backgroundColor: color, opacity: 0.28 }]} />
      <View style={{ height: `${(done / total) * 100}%`, backgroundColor: color }} />
    </View>
  );
}

const s = StyleSheet.create({
  plates: { flexDirection: 'row', height: HEIGHT, alignItems: 'center' },
  bar: {
    position: 'absolute',
    left: 0,
    right: 0,
    height: 6,
    borderRadius: 3,
    backgroundColor: colors.steel,
  },
  day: { flex: 1, flexDirection: 'row', gap: 3, alignItems: 'center', justifyContent: 'center' },
  plate: {
    flexShrink: 1,
    width: 18,
    borderRadius: 5,
    overflow: 'hidden',
    justifyContent: 'flex-end',
    backgroundColor: colors.white, // hides the bar behind unfilled plates
  },
  names: { flexDirection: 'row', marginTop: 8 },
  name: { fontSize: 13, color: colors.quiet, paddingHorizontal: 5, paddingVertical: 2 },
  today: {
    color: colors.white,
    backgroundColor: colors.ink,
    fontWeight: '600',
    borderRadius: 5,
    overflow: 'hidden',
  },
});
