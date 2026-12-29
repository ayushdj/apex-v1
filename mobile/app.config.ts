import type { ExpoConfig } from 'expo/config';

// Settings come from mobile/.env. See .env.example.
function setting(name: string): string {
  const value = process.env[name];
  if (!value) throw new Error(`${name} is not set. See mobile/.env.example`);
  return value;
}

setting('EXPO_PUBLIC_API_URL');
setting('EXPO_PUBLIC_GOOGLE_WEB_CLIENT_ID');
const iosClientId = setting('EXPO_PUBLIC_GOOGLE_IOS_CLIENT_ID');

const config: ExpoConfig = {
  name: 'Apex',
  slug: 'apex',
  version: '1.0.0',
  orientation: 'portrait',
  icon: './assets/icon.png',
  userInterfaceStyle: 'light',
  // Must match the bundle ID of the iOS client in the Google Cloud console.
  ios: { bundleIdentifier: 'com.ayushdj.apex', supportsTablet: false },
  plugins: [
    'expo-secure-store',
    [
      'expo-font',
      {
        fonts: [
          './node_modules/@expo-google-fonts/barlow-semi-condensed/600SemiBold/BarlowSemiCondensed_600SemiBold.ttf',
        ],
      },
    ],
    [
      '@react-native-google-signin/google-signin',
      // Google returns to the app through this address: the client ID, reversed.
      { iosUrlScheme: iosClientId.split('.').reverse().join('.') },
    ],
  ],
};

export default config;
