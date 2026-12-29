import { StyleSheet, Text, View } from 'react-native';

import type { Exercise } from '../api';
import { colors } from '../theme';
import { amount, weight } from './sessions';

/** "3 × 8  Chest press", with the weight at the end of the line. */
export function ExerciseText({ exercise }: { exercise: Exercise }) {
  return (
    <View>
      <View style={s.line}>
        <Text style={s.name}>
          <Text style={s.amount}>{amount(exercise)}</Text>
          {'  '}
          {exercise.name}
        </Text>
        {exercise.weight && <Text style={s.weight}>{weight(exercise)}</Text>}
      </View>
      {exercise.notes && <Text style={s.notes}>{exercise.notes}</Text>}
    </View>
  );
}

const s = StyleSheet.create({
  line: { flexDirection: 'row', gap: 12, alignItems: 'baseline' },
  name: { flex: 1, fontSize: 17, color: colors.ink },
  amount: { fontWeight: '600', fontVariant: ['tabular-nums'] },
  weight: { fontSize: 15, color: colors.quiet, fontVariant: ['tabular-nums'] },
  notes: { fontSize: 14, color: colors.quiet, marginTop: 2 },
});
