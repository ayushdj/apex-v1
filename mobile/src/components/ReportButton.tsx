import { SymbolView } from 'expo-symbols';
import { useState } from 'react';
import { Alert, Pressable, StyleSheet, Text } from 'react-native';

import type { ReportReason } from '../api';
import { colors } from '../theme';

const REASONS: [string, ReportReason][] = [
  ['It could hurt someone', 'unsafe'],
  ["It's wrong", 'wrong'],
  ["It's offensive", 'offensive'],
  ['Something else', 'other'],
];

/** Lets the user say that one of the coach's answers was bad. */
export function ReportButton({ onReport }: { onReport: (reason: ReportReason) => Promise<boolean> }) {
  const [reported, setReported] = useState(false);

  function ask() {
    Alert.alert('Report this answer?', 'The people who run Apex will read it and your message.', [
      ...REASONS.map(([text, reason]) => ({
        text,
        onPress: async () => setReported(await onReport(reason)),
      })),
      { text: 'Cancel', style: 'cancel' as const },
    ]);
  }

  return (
    <Pressable
      accessibilityRole="button"
      accessibilityLabel={reported ? 'Reported' : 'Report this answer'}
      disabled={reported}
      hitSlop={12}
      onPress={ask}
      style={s.row}
    >
      <SymbolView name={reported ? 'flag.fill' : 'flag'} size={14} tintColor={colors.quiet} />
      <Text style={s.text}>{reported ? 'Reported. Thank you.' : 'Report'}</Text>
    </Pressable>
  );
}

const s = StyleSheet.create({
  row: { flexDirection: 'row', alignItems: 'center', gap: 6, alignSelf: 'flex-start' },
  text: { fontSize: 14, color: colors.quiet },
});
