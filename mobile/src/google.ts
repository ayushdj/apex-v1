import {
  GoogleSignin,
  isErrorWithCode,
  isSuccessResponse,
  statusCodes,
} from '@react-native-google-signin/google-signin';

GoogleSignin.configure({
  // Google makes the token for the server's client ID, which is what the server checks.
  webClientId: process.env.EXPO_PUBLIC_GOOGLE_WEB_CLIENT_ID,
  iosClientId: process.env.EXPO_PUBLIC_GOOGLE_IOS_CLIENT_ID,
});

/** Opens Google's sign-in. Gives the ID token, or null if the user changed their mind. */
export async function askGoogle(): Promise<string | null> {
  try {
    const answer = await GoogleSignin.signIn();
    if (!isSuccessResponse(answer)) return null;
    if (!answer.data.idToken) throw new Error('Google gave no ID token');
    return answer.data.idToken;
  } catch (error) {
    if (isErrorWithCode(error) && error.code === statusCodes.IN_PROGRESS) return null;
    throw error;
  }
}

/** Lets the user choose another account next time. */
export async function forgetGoogle(): Promise<void> {
  await GoogleSignin.signOut();
}

/** Takes back the access the user gave Apex at Google. */
export async function leaveGoogle(): Promise<void> {
  await GoogleSignin.revokeAccess();
}
