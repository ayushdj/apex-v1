import { Pressable, StyleSheet, Text } from 'react-native';

import { colors } from '../theme';

type Props = {
  title: string;
  onPress: () => void;
  quiet?: boolean;
  danger?: boolean; // for what can't be undone
  disabled?: boolean;
};

export function Button({ title, onPress, quiet, danger, disabled }: Props) {
  return (
    <Pressable
      accessibilityRole="button"
      disabled={disabled}
      onPress={onPress}
      style={({ pressed }) => [
        s.button,
        (quiet || danger) && s.quiet,
        (pressed || disabled) && { opacity: 0.5 },
      ]}
    >
      <Text style={[s.text, quiet && { color: colors.ink }, danger && { color: colors.red }]}>{title}</Text>
    </Pressable>
  );
}

const s = StyleSheet.create({
  button: {
    minHeight: 48,
    borderRadius: 10,
    paddingHorizontal: 20,
    paddingVertical: 12,
    alignItems: 'center',
    justifyContent: 'center',
    backgroundColor: colors.ink,
  },
  quiet: { backgroundColor: colors.white, borderWidth: 1, borderColor: colors.steel },
  text: { color: colors.white, fontSize: 16, fontWeight: '600' },
});
