import { SymbolView } from 'expo-symbols';
import type { ReactNode } from 'react';
import { Pressable, StyleSheet, View } from 'react-native';

import { colors } from '../theme';

type Props = {
  label: string;
  checked: boolean;
  color: string;
  onToggle: () => void;
  children: ReactNode;
};

/** One thing to tick off. The whole row can be tapped. */
export function CheckRow({ label, checked, color, onToggle, children }: Props) {
  return (
    <Pressable
      accessibilityRole="checkbox"
      accessibilityState={{ checked }}
      accessibilityLabel={label}
      onPress={onToggle}
      style={({ pressed }) => [s.row, pressed && { opacity: 0.5 }]}
    >
      <View style={[s.box, checked && { backgroundColor: color, borderColor: color }]}>
        {checked && (
          <SymbolView
            name="checkmark"
            size={15}
            weight="bold"
            // White on yellow is too faint to read.
            tintColor={color === colors.yellow ? colors.ink : colors.white}
          />
        )}
      </View>
      <View style={{ flex: 1 }}>{children}</View>
    </Pressable>
  );
}

const s = StyleSheet.create({
  row: { flexDirection: 'row', alignItems: 'center', gap: 14, minHeight: 52, paddingVertical: 8 },
  box: {
    width: 28,
    height: 28,
    borderRadius: 8,
    borderWidth: 2,
    borderColor: colors.steel,
    alignItems: 'center',
    justifyContent: 'center',
  },
});
