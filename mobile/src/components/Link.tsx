import { Alert, Linking, Pressable, StyleSheet, Text } from 'react-native';

import { colors } from '../theme';

/** Opens a web page, or an email when the address starts with "mailto:". */
export function Link({ title, to }: { title: string; to: string }) {
  const open = () =>
    Linking.openURL(to).catch(() => Alert.alert(title, to.replace('mailto:', '')));
  return (
    <Pressable accessibilityRole="link" onPress={open} style={s.link}>
      <Text style={s.text}>{title}</Text>
    </Pressable>
  );
}

const s = StyleSheet.create({
  link: { minHeight: 44, justifyContent: 'center', alignSelf: 'flex-start' },
  text: { fontSize: 17, color: colors.blue },
});
