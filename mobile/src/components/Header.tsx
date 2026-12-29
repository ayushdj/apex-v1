import { SymbolView } from 'expo-symbols';
import { Pressable, StyleSheet, Text, View } from 'react-native';

import { colors, display } from '../theme';

type Props = { title: string; detail?: string; onAccount: () => void };

export function Header({ title, detail, onAccount }: Props) {
  return (
    <View style={s.row}>
      <View style={{ flex: 1 }}>
        <Text accessibilityRole="header" style={s.title}>
          {title}
        </Text>
        {detail && <Text style={s.detail}>{detail}</Text>}
      </View>
      <Pressable accessibilityRole="button" accessibilityLabel="Account" hitSlop={10} onPress={onAccount}>
        <SymbolView name="person.crop.circle" size={30} tintColor={colors.ink} />
      </Pressable>
    </View>
  );
}

const s = StyleSheet.create({
  row: { flexDirection: 'row', alignItems: 'center', gap: 16 },
  title: { fontFamily: display, fontSize: 38, lineHeight: 44, color: colors.ink },
  detail: { fontSize: 16, color: colors.quiet },
});
