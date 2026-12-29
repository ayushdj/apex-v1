import { GoogleSigninButton } from '@react-native-google-signin/google-signin';
import { useState } from 'react';
import { ActivityIndicator, StyleSheet, Text, View } from 'react-native';
import { SafeAreaView } from 'react-native-safe-area-context';

import { ApiError, privacyPolicy, signIn } from '../api';
import { Link } from '../components/Link';
import { askGoogle } from '../google';
import { colors, display, plateColor } from '../theme';

const PLATES = [
  [plateColor.strength, 96],
  [plateColor.dance, 150],
  [plateColor.yoga, 64],
  [plateColor.cardio, 122],
] as const;

export function SignIn({ onSignedIn }: { onSignedIn: (token: string) => Promise<void> }) {
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');

  async function start() {
    setBusy(true);
    setError('');
    try {
      const idToken = await askGoogle();
      if (idToken) await onSignedIn((await signIn(idToken)).token);
    } catch (e) {
      if (!(e instanceof ApiError)) console.warn(e);
      setError(
        e instanceof ApiError ? e.message : "Google sign-in didn't work. Please try again.",
      );
    } finally {
      setBusy(false);
    }
  }

  return (
    <SafeAreaView style={s.page}>
      <View style={s.barbell} accessible={false}>
        <View style={s.bar} />
        {PLATES.map(([color, height]) => (
          <View key={color} style={[s.plate, { backgroundColor: color, height }]} />
        ))}
      </View>
      <View style={{ gap: 12 }}>
        <Text accessibilityRole="header" style={s.title}>
          Workouts that fit around your week
        </Text>
        <Text style={s.text}>
          Tell Apex about your classes, sports and free days. It drafts a weekly plan, and you
          decide whether to save it.
        </Text>
      </View>
      <View style={{ gap: 14, minHeight: 90 }}>
        {busy ? (
          <ActivityIndicator color={colors.ink} style={{ height: 48 }} />
        ) : (
          <GoogleSigninButton
            size={GoogleSigninButton.Size.Wide}
            color={GoogleSigninButton.Color.Light}
            onPress={start}
            style={{ marginLeft: -4 }}
          />
        )}
        {!!error && (
          <Text accessibilityRole="alert" style={{ fontSize: 16, color: colors.red }}>
            {error}
          </Text>
        )}
        <Link title="Privacy policy" to={privacyPolicy} />
      </View>
    </SafeAreaView>
  );
}

const s = StyleSheet.create({
  page: {
    flex: 1,
    paddingHorizontal: 28,
    justifyContent: 'center',
    gap: 40,
    backgroundColor: colors.white,
  },
  // Runs off the left edge, like the sleeve of a bar on a rack.
  barbell: { height: 160, flexDirection: 'row', alignItems: 'center', gap: 10, paddingLeft: 24 },
  bar: {
    position: 'absolute',
    left: -28,
    width: 290,
    height: 14,
    borderRadius: 4,
    backgroundColor: colors.steel,
  },
  plate: { width: 34, borderRadius: 9 },
  title: { fontFamily: display, fontSize: 40, lineHeight: 44, color: colors.ink },
  text: { fontSize: 17, lineHeight: 25, color: colors.quiet },
});
