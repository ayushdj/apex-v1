import { StyleSheet, Text, View } from 'react-native';

import { colors } from '../theme';

/** The coach's words. Models write some Markdown, so bold and lists are shown as such. */
export function CoachText({ text }: { text: string }) {
  const lines = text.split('\n').filter((line) => line.trim());
  return (
    <View style={{ gap: 8 }}>
      {lines.map((line, i) => {
        const [, bullet, words] = line.match(/^\s*(?:([-*•]|\d+[.)])\s+|#+\s+)?(.*)$/)!;
        return (
          <View key={i} style={s.line}>
            {bullet && <Text style={s.text}>{/\d/.test(bullet) ? bullet : '•'}</Text>}
            <Text selectable style={[s.text, { flex: 1 }]}>
              {words.split('**').map((part, j) => (
                <Text key={j} style={j % 2 ? { fontWeight: '600' } : undefined}>
                  {part}
                </Text>
              ))}
            </Text>
          </View>
        );
      })}
    </View>
  );
}

const s = StyleSheet.create({
  line: { flexDirection: 'row', gap: 8 },
  text: { fontSize: 17, lineHeight: 24, color: colors.ink },
});
