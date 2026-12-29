import { SymbolView } from 'expo-symbols';
import { useCallback, useEffect, useMemo, useRef, useState } from 'react';
import {
  ActivityIndicator,
  FlatList,
  Keyboard,
  Pressable,
  ScrollView,
  StyleSheet,
  Text,
  TextInput,
  View,
} from 'react-native';

import type { Api, ApiError, History, Me, Message } from '../api';
import { AiConsent } from '../components/AiConsent';
import { Button } from '../components/Button';
import { CoachText } from '../components/CoachText';
import { DraftCard } from '../components/DraftCard';
import { Header } from '../components/Header';
import { ReportButton } from '../components/ReportButton';
import { colors, display } from '../theme';

type Props = {
  api: Api;
  me: Me | null | undefined; // undefined while loading, null if it couldn't be loaded
  onAllowed: () => Promise<unknown>; // AI coaching was turned on
  onAccount: () => void;
  onSeePlan: () => void;
  onError: (error: ApiError) => string; // what to show
  refresh: number; // changes when the app comes back to the front
};

export function Chat({ api, me, onAllowed, onAccount, onSeePlan, onError, refresh }: Props) {
  const [messages, setMessages] = useState<Message[] | null>(null); // oldest first
  const [hasMore, setHasMore] = useState(false);
  const [answering, setAnswering] = useState(false); // to a message sent earlier
  const [sending, setSending] = useState<string | null>(null);
  const [text, setText] = useState('');
  const [error, setError] = useState('');
  const [allowing, setAllowing] = useState(false);
  const loadingOlder = useRef(false);

  // iOS keeps a tall message box tall after it is emptied, so start a new one.
  const [box, setBox] = useState(0);
  function clearText() {
    setText('');
    setBox((n) => n + 1);
  }

  /** Gets the latest messages, keeping any older ones that were loaded. */
  const load = useCallback(async (): Promise<History> => {
    const latest = await api.history();
    const start = latest.messages.length ? Date.parse(latest.messages[0].createdAt) : 0;
    setMessages((old) => {
      const older = (old ?? []).filter((m) => Date.parse(m.createdAt) < start);
      if (!older.length) setHasMore(latest.hasMore);
      return [...older, ...latest.messages];
    });
    setAnswering(latest.answering);
    return latest;
  }, [api]);

  const reload = useCallback(() => {
    load().then(
      () => setError(''),
      (e) => setError(onError(e)),
    );
  }, [load, onError]);

  useEffect(reload, [reload, refresh]);

  // The app was closed, or lost its connection, while the coach was still answering.
  useEffect(() => {
    if (!answering || sending) return;
    const timer = setInterval(() => load().catch(() => {}), 3000);
    return () => clearInterval(timer);
  }, [answering, sending, load]);

  async function loadOlder() {
    if (!hasMore || !messages || loadingOlder.current) return;
    loadingOlder.current = true;
    try {
      const older = await api.history(messages[0].createdAt);
      setMessages((now) => [...older.messages, ...(now ?? [])]);
      setHasMore(older.hasMore);
    } catch (e) {
      setError(onError(e as ApiError));
    } finally {
      loadingOlder.current = false;
    }
  }

  async function send(words: string) {
    words = words.trim();
    if (!words || sending || answering) return;
    const known = new Set(messages?.map((m) => m.id));
    setSending(words);
    Keyboard.dismiss();
    clearText();
    setError('');
    let failed: ApiError | null = null;
    try {
      await api.send(words);
    } catch (e) {
      failed = e as ApiError;
    }
    const latest = await load().catch(() => null);
    // If the server has the message, the answer is there or on its way.
    const arrived = latest?.messages.some((m) => m.role === 'user' && !known.has(m.id));
    if (failed && !arrived) {
      setError(onError(failed));
      setText((typed) => typed || words);
    }
    setSending(null);
  }

  async function allowAi() {
    setAllowing(true);
    setError('');
    try {
      await api.allowAi(true);
      await onAllowed();
    } catch (e) {
      setError(onError(e as ApiError));
    } finally {
      setAllowing(false);
    }
  }

  const newestFirst = useMemo(() => [...(messages ?? [])].reverse(), [messages]);
  const busy = sending !== null || answering;
  const needsConsent = me?.aiConsent === false;
  const loading = messages === null || me === undefined;
  const canSend = !busy && messages !== null && text.trim() !== '';

  return (
    <View style={{ flex: 1 }}>
      <View style={s.header}>
        <Header title="Chat" onAccount={onAccount} />
      </View>

      {loading ? (
        <View style={s.middle}>
          {error ? (
            <Button quiet title="Try again" onPress={reload} />
          ) : (
            <ActivityIndicator color={colors.ink} />
          )}
        </View>
      ) : messages.length === 0 && needsConsent ? (
        <ScrollView contentContainerStyle={s.firstTime}>
          <AiConsent onAllow={allowAi} busy={allowing} />
        </ScrollView>
      ) : messages.length === 0 && !busy ? (
        <View style={s.start}>
          <Text style={s.question}>What does your week look like?</Text>
          <Text style={s.hint}>
            Mention your goals, any classes or sports, the days you can train, your equipment and
            any injuries.
          </Text>
        </View>
      ) : (
        <FlatList
          inverted
          data={newestFirst}
          keyExtractor={(m) => m.id}
          contentContainerStyle={s.messages}
          keyboardDismissMode="interactive"
          keyboardShouldPersistTaps="handled"
          onEndReached={loadOlder}
          ListHeaderComponent={
            busy ? (
              <View style={{ gap: 20, paddingTop: 20 }}>
                {sending && <Mine text={sending} />}
                <View style={s.thinking}>
                  <ActivityIndicator color={colors.quiet} />
                  <Text style={s.hint}>Thinking. A new plan can take a minute.</Text>
                </View>
              </View>
            ) : null
          }
          ListFooterComponent={hasMore ? <ActivityIndicator color={colors.quiet} /> : null}
          renderItem={({ item, index }) =>
            item.role === 'user' ? (
              <Mine text={item.text} />
            ) : (
              <View style={{ gap: 14 }}>
                <CoachText text={item.text} />
                {item.plan && (
                  <DraftCard
                    plan={item.plan}
                    waiting={index === 0 && !busy && !needsConsent && item.plan.status === 'draft'}
                    onApprove={() => send('Yes, save this plan.')}
                    onSeePlan={onSeePlan}
                  />
                )}
                <ReportButton
                  onReport={(reason) =>
                    api.report(item.id, reason).then(
                      () => true,
                      (e) => {
                        setError(onError(e));
                        return false;
                      },
                    )
                  }
                />
              </View>
            )
          }
        />
      )}

      {!!error && (
        <Text accessibilityRole="alert" style={s.error}>
          {error}
        </Text>
      )}
      {!loading && needsConsent && messages.length > 0 && (
        <ScrollView style={s.consentBelow}>
          <AiConsent onAllow={allowAi} busy={allowing} />
        </ScrollView>
      )}
      {!needsConsent && (
        <View style={s.composer}>
          <TextInput
            key={box}
            accessibilityLabel="Message"
            placeholder="Message your coach"
            placeholderTextColor={colors.quiet}
            multiline
            maxLength={4000}
            value={text}
            onChangeText={setText}
            style={s.input}
          />
          <Pressable
            accessibilityRole="button"
            accessibilityLabel="Send"
            accessibilityState={{ disabled: !canSend }}
            disabled={!canSend}
            onPress={() => send(text)}
            style={[s.send, !canSend && { backgroundColor: colors.steel }]}
          >
            <SymbolView name="arrow.up" size={20} weight="bold" tintColor={colors.white} />
          </Pressable>
        </View>
      )}
    </View>
  );
}

const Mine = ({ text }: { text: string }) => (
  <View style={s.mine}>
    <Text selectable style={s.mineText}>
      {text}
    </Text>
  </View>
);

const s = StyleSheet.create({
  header: { paddingHorizontal: 20, paddingVertical: 8 },
  middle: { flex: 1, alignItems: 'center', justifyContent: 'center' },
  firstTime: { flexGrow: 1, justifyContent: 'flex-end' },
  consentBelow: {
    flexGrow: 0,
    flexShrink: 0, // the messages above make room, so the button is in view
    maxHeight: '85%',
    borderTopWidth: StyleSheet.hairlineWidth,
    borderTopColor: colors.steel,
  },
  start: { flex: 1, justifyContent: 'flex-end', padding: 20, gap: 10 },
  question: { fontFamily: display, fontSize: 32, lineHeight: 36, color: colors.ink },
  hint: { fontSize: 16, lineHeight: 23, color: colors.quiet },
  messages: { padding: 20, gap: 20 },
  mine: {
    alignSelf: 'flex-end',
    maxWidth: '85%',
    paddingHorizontal: 16,
    paddingVertical: 10,
    borderRadius: 18,
    borderBottomRightRadius: 4,
    backgroundColor: colors.ink,
  },
  mineText: { fontSize: 17, lineHeight: 23, color: colors.white },
  thinking: { flexDirection: 'row', alignItems: 'center', gap: 10 },
  error: { paddingHorizontal: 20, paddingBottom: 8, fontSize: 15, color: colors.red },
  composer: {
    flexDirection: 'row',
    alignItems: 'flex-end',
    gap: 10,
    paddingHorizontal: 16,
    paddingVertical: 8,
  },
  input: {
    flex: 1,
    minHeight: 44,
    maxHeight: 170,
    paddingHorizontal: 16,
    paddingTop: 11,
    paddingBottom: 11,
    borderRadius: 22,
    fontSize: 17,
    color: colors.ink,
    backgroundColor: colors.fog,
  },
  send: {
    width: 44,
    height: 44,
    borderRadius: 22,
    alignItems: 'center',
    justifyContent: 'center',
    backgroundColor: colors.ink,
  },
});
