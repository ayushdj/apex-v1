/** Stand-ins for what only a real phone has: its keychain, screen edges and Google's sign-in. */

process.env.EXPO_PUBLIC_API_URL = 'http://server';

jest.mock(
  'react-native-safe-area-context',
  () => require('react-native-safe-area-context/jest/mock').default,
);

jest.mock('expo-secure-store', () => {
  const kept = new Map<string, string>();
  return {
    getItemAsync: async (key: string) => kept.get(key) ?? null,
    setItemAsync: async (key: string, value: string) => void kept.set(key, value),
    deleteItemAsync: async (key: string) => void kept.delete(key),
  };
});

jest.mock('@react-native-google-signin/google-signin', () => {
  const { Pressable, Text } = require('react-native');
  const GoogleSigninButton = ({ onPress }: { onPress: () => void }) => (
    require('react').createElement(
      Pressable,
      { accessibilityRole: 'button', onPress },
      require('react').createElement(Text, null, 'Sign in with Google'),
    )
  );
  GoogleSigninButton.Size = {};
  GoogleSigninButton.Color = {};
  return {
    GoogleSigninButton,
    GoogleSignin: {
      configure: jest.fn(),
      signIn: jest.fn(),
      signOut: jest.fn(async () => null),
      revokeAccess: jest.fn(async () => null),
    },
    isSuccessResponse: (answer: { type: string }) => answer.type === 'success',
    isErrorWithCode: (error: { code?: string }) => !!error.code,
    statusCodes: { IN_PROGRESS: 'IN_PROGRESS' },
  };
});
