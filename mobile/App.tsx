import * as SecureStore from 'expo-secure-store';
import { StatusBar } from 'expo-status-bar';
import { SymbolView } from 'expo-symbols';
import { useCallback, useEffect, useMemo, useState } from 'react';
import {
  Alert,
  AppState,
  Keyboard,
  KeyboardAvoidingView,
  Pressable,
  StyleSheet,
  Text,
  View,
} from 'react-native';
import { SafeAreaProvider, SafeAreaView } from 'react-native-safe-area-context';

import { ApiError, connect } from './src/api';
import { forgetGoogle } from './src/google';
import { Chat } from './src/pages/Chat';
import { MyPlan } from './src/pages/MyPlan';
import { SignIn } from './src/pages/SignIn';
import { colors } from './src/theme';

const TOKEN = 'token'; // its name in the phone's keychain

export default function App() {
  // undefined until the keychain has been read
  const [token, setToken] = useState<string | null>();

  useEffect(() => {
    SecureStore.getItemAsync(TOKEN).then(setToken, () => setToken(null));
  }, []);

  const signedIn = useCallback(async (newToken: string) => {
    await SecureStore.setItemAsync(TOKEN, newToken);
    setToken(newToken);
  }, []);

  const signedOut = useCallback(async () => {
    setToken(null);
    await Promise.allSettled([SecureStore.deleteItemAsync(TOKEN), forgetGoogle()]);
  }, []);

  return (
    <SafeAreaProvider>
      <StatusBar style="dark" />
      {token ? (
        <Pages key={token} token={token} onSignedOut={signedOut} />
      ) : (
        token === null && <SignIn onSignedIn={signedIn} />
      )}
    </SafeAreaProvider>
  );
}

type Page = 'chat' | 'plan';

function Pages({ token, onSignedOut }: { token: string; onSignedOut: () => void }) {
  const api = useMemo(() => connect(token), [token]);
  const [page, setPage] = useState<Page>('chat');
  const [refresh, setRefresh] = useState(0);
  const [typing, setTyping] = useState(false);

  useEffect(() => {
    const listeners = [
      AppState.addEventListener('change', (state) => {
        if (state === 'active') setRefresh((n) => n + 1);
      }),
      Keyboard.addListener('keyboardWillShow', () => setTyping(true)),
      Keyboard.addListener('keyboardWillHide', () => setTyping(false)),
    ];
    return () => listeners.forEach((l) => l.remove());
  }, []);

  const onError = useCallback(
    (error: ApiError) => {
      if (error.status === 401) onSignedOut(); // the login expired
      return error.message;
    },
    [onSignedOut],
  );

  function open(next: Page) {
    Keyboard.dismiss();
    setPage(next);
    if (next === 'plan') setRefresh((n) => n + 1); // the coach may have saved a plan
  }

  async function account() {
    const me = await api.me().catch(() => null);
    Alert.alert(me?.name || 'Your account', me?.email, [
      { text: 'Cancel', style: 'cancel' },
      {
        text: 'Sign out',
        style: 'destructive',
        onPress: async () => {
          await api.signOut().catch(() => {}); // sign out here even without a connection
          onSignedOut();
        },
      },
    ]);
  }

  const shared = { api, onError, refresh, onAccount: account };
  return (
    <SafeAreaView edges={['top']} style={{ flex: 1, backgroundColor: colors.white }}>
      <KeyboardAvoidingView behavior="padding" style={{ flex: 1 }}>
        {/* Both pages stay open, so a half-written message isn't lost. */}
        <View style={page === 'chat' ? { flex: 1 } : { display: 'none' }}>
          <Chat {...shared} onSeePlan={() => open('plan')} />
        </View>
        <View style={page === 'plan' ? { flex: 1 } : { display: 'none' }}>
          <MyPlan {...shared} onChat={() => open('chat')} />
        </View>
      </KeyboardAvoidingView>
      {!typing && (
        <SafeAreaView edges={['bottom']} style={s.tabs} accessibilityRole="tablist">
          <Tab title="Chat" icon="bubble.left" on={page === 'chat'} onPress={() => open('chat')} />
          <Tab title="My Plan" icon="checklist" on={page === 'plan'} onPress={() => open('plan')} />
        </SafeAreaView>
      )}
    </SafeAreaView>
  );
}

type TabProps = {
  title: string;
  icon: 'bubble.left' | 'checklist';
  on: boolean;
  onPress: () => void;
};

function Tab({ title, icon, on, onPress }: TabProps) {
  const color = on ? colors.ink : colors.quiet;
  return (
    <Pressable
      accessibilityRole="tab"
      accessibilityLabel={title}
      accessibilityState={{ selected: on }}
      onPress={onPress}
      style={s.tab}
    >
      <SymbolView name={icon} size={24} weight={on ? 'bold' : 'regular'} tintColor={color} />
      <Text maxFontSizeMultiplier={1.4} style={{ fontSize: 12, fontWeight: on ? '700' : '400', color }}>
        {title}
      </Text>
    </Pressable>
  );
}

const s = StyleSheet.create({
  tabs: {
    flexDirection: 'row',
    borderTopWidth: StyleSheet.hairlineWidth,
    borderTopColor: colors.steel,
  },
  tab: { flex: 1, alignItems: 'center', gap: 3, paddingVertical: 8 },
});
