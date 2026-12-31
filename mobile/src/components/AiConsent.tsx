import { StyleSheet, Text, View } from 'react-native';

import { privacyPolicy } from '../api';
import { colors, display } from '../theme';
import { Button } from './Button';
import { Link } from './Link';

/** Asks before anything is sent to the AI service. Apple requires this. */
export function AiConsent({ onAllow, busy }: { onAllow: () => void; busy: boolean }) {
  return (
    <View style={s.panel}>
      <Text accessibilityRole="header" style={s.title}>
        Allow AI coaching?
      </Text>
      <Text style={s.text}>
        To answer you, Apex sends your messages, training details, plans and what you tick off to
        OpenRouter, which passes them to a company that runs the AI model. That includes any
        injuries or health conditions you mention. Your name and email address aren't sent.
      </Text>
      <Text style={s.text}>
        It also does this on Sundays, so your coach can draft your next week. You approve every plan
        before it's saved.
      </Text>
      <Text style={s.text}>
        The coach can be wrong and isn't a doctor. Ask a professional about pain or a health
        condition.
      </Text>
      <Button title="Allow AI coaching" onPress={onAllow} disabled={busy} />
      <Text style={s.quiet}>
        You can turn either off under Account. Saved plans work without them.
      </Text>
      <Link title="Privacy policy" to={privacyPolicy} />
    </View>
  );
}

const s = StyleSheet.create({
  panel: { padding: 20, gap: 14 },
  title: { fontFamily: display, fontSize: 32, lineHeight: 36, color: colors.ink },
  text: { fontSize: 17, lineHeight: 24, color: colors.ink },
  quiet: { fontSize: 15, lineHeight: 21, color: colors.quiet },
});
