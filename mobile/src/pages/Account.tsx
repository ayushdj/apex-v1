import { useState } from 'react';
import { Alert, Modal, Pressable, ScrollView, StyleSheet, Switch, Text, View } from 'react-native';

import { type Api, type ApiError, type Me, privacyPolicy } from '../api';
import { Button } from '../components/Button';
import { Link } from '../components/Link';
import { colors, display } from '../theme';

type Props = {
  api: Api;
  me: Me | null | undefined; // empty when it couldn't be loaded
  onChanged: () => Promise<unknown>; // loads it again
  onClose: () => void;
  onSignOut: () => void;
  onDeleted: () => void;
  onError: (error: ApiError) => string; // what to show
};

export function Account({ api, me, onChanged, onClose, onSignOut, onDeleted, onError }: Props) {
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');

  async function run(action: () => Promise<unknown>) {
    setBusy(true);
    setError('');
    try {
      await action();
    } catch (e) {
      setError(onError(e as ApiError));
    } finally {
      setBusy(false);
    }
  }

  const askToDelete = () =>
    Alert.alert(
      'Delete your account?',
      "This permanently deletes your profile, chat, plans and check marks. It can't be undone.",
      [
        { text: 'Cancel', style: 'cancel' },
        {
          text: 'Delete account',
          style: 'destructive',
          onPress: () =>
            run(async () => {
              await api.deleteAccount();
              onDeleted();
            }),
        },
      ],
    );

  return (
    <Modal animationType="slide" presentationStyle="pageSheet" onRequestClose={onClose}>
      <ScrollView contentContainerStyle={s.page}>
        <View style={s.top}>
          <Text accessibilityRole="header" style={s.title}>
            Account
          </Text>
          <Pressable accessibilityRole="button" hitSlop={12} onPress={onClose}>
            <Text style={s.done}>Done</Text>
          </Pressable>
        </View>

        {me && (
          <View>
            <Text style={s.name}>{me.name}</Text>
            <Text style={s.quiet}>{me.email}</Text>
          </View>
        )}

        {me && (
          <View style={{ gap: 6 }}>
            <View style={s.row}>
              <Text style={s.name}>AI coaching</Text>
              <Switch
                accessibilityLabel="AI coaching"
                value={me.aiConsent}
                disabled={busy}
                trackColor={{ true: colors.green }}
                onValueChange={(on) => run(() => api.allowAi(on).then(onChanged))}
              />
            </View>
            <Text style={s.quiet}>
              Lets Apex send your messages, training details, plans and what you tick off to its AI
              service. When it's off you can't chat, but saved plans still work.
            </Text>
          </View>
        )}

        {me?.aiConsent && (
          <View style={{ gap: 6 }}>
            <View style={s.row}>
              <Text style={s.name}>Weekly plans</Text>
              <Switch
                accessibilityLabel="Weekly plans"
                value={me.weeklyPlans}
                disabled={busy}
                trackColor={{ true: colors.green }}
                onValueChange={(on) => run(() => api.setWeeklyPlans(on).then(onChanged))}
              />
            </View>
            <Text style={s.quiet}>
              On Sunday afternoons, your coach drafts next week from what you ticked off. It waits in
              Chat until you save it.
            </Text>
          </View>
        )}

        <View>
          <Link title="Privacy policy" to={privacyPolicy} />
          {me && <Link title="Contact us" to={`mailto:${me.contactEmail}`} />}
        </View>

        {!!error && (
          <Text accessibilityRole="alert" style={s.error}>
            {error}
          </Text>
        )}
        <View style={{ gap: 12 }}>
          <Button quiet title="Sign out" onPress={onSignOut} disabled={busy} />
          <Button danger title="Delete account" onPress={askToDelete} disabled={busy} />
        </View>
      </ScrollView>
    </Modal>
  );
}

const s = StyleSheet.create({
  page: { padding: 20, gap: 28 },
  top: { flexDirection: 'row', alignItems: 'center', justifyContent: 'space-between' },
  title: { fontFamily: display, fontSize: 38, lineHeight: 44, color: colors.ink },
  done: { fontSize: 17, fontWeight: '600', color: colors.blue },
  name: { fontSize: 17, fontWeight: '600', color: colors.ink },
  quiet: { fontSize: 15, lineHeight: 21, color: colors.quiet },
  row: { flexDirection: 'row', alignItems: 'center', justifyContent: 'space-between' },
  error: { fontSize: 15, color: colors.red },
});
