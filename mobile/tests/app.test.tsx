/** The whole app, used the way a person would, against a stand-in server. */

import { GoogleSignin } from '@react-native-google-signin/google-signin';
import { act, fireEvent, render, screen, userEvent, waitFor } from '@testing-library/react-native';
import * as SecureStore from 'expo-secure-store';
import { Alert, Linking } from 'react-native';

import App from '../App';
import { makePlan, Server } from './server';

const MONDAY = '2026-12-28';
const NEXT_MONDAY = '2027-01-04';

let server: Server;
const user = userEvent.setup();
const googleSignIn = GoogleSignin.signIn as jest.Mock;

beforeEach(async () => {
  jest.clearAllMocks();
  jest.useFakeTimers({ now: new Date(2026, 11, 28, 9) }); // that Monday, 9 in the morning
  server = new Server();
  global.fetch = server.fetch as unknown as typeof fetch;
  await SecureStore.deleteItemAsync('token');
  jest.spyOn(Alert, 'alert').mockImplementation(() => {});
  jest.spyOn(console, 'warn').mockImplementation(() => {});
});

afterEach(() => jest.restoreAllMocks());

const press = async (name: string | RegExp, role = 'button') =>
  user.press(await screen.findByRole(role, { name }));

async function signIn(who = 'ada') {
  googleSignIn.mockResolvedValueOnce({ type: 'success', data: { idToken: who } });
  await press('Sign in with Google');
  await screen.findByRole('header', { name: 'Chat' });
}

async function openSignedIn() {
  await render(<App />);
  await signIn();
}

async function signOut() {
  await press('Account');
  await press('Sign out');
  await screen.findByText('Sign in with Google');
}

/** Presses a button in the last question the phone asked. */
async function choose(text: string) {
  await waitFor(() => expect(Alert.alert).toHaveBeenCalled());
  const buttons = (Alert.alert as jest.Mock).mock.lastCall[2];
  await act(async () => buttons.find((b: { text: string }) => b.text === text).onPress());
}

async function type(text: string) {
  await user.type(await screen.findByLabelText('Message'), text);
  await press('Send');
}

const row = (name: string | RegExp) => screen.findByRole('checkbox', { name });
const signInPage = () => screen.findByText('Workouts that fit around your week');

describe('signing in', () => {
  test('stays signed in after the app is closed', async () => {
    await openSignedIn();
    await screen.unmount();
    await render(<App />);
    expect(await screen.findByRole('header', { name: 'Chat' })).toBeOnTheScreen();
  });

  test('changing your mind is not an error', async () => {
    await render(<App />);
    googleSignIn.mockResolvedValueOnce({ type: 'cancelled', data: null });
    await press('Sign in with Google');
    expect(await screen.findByText('Sign in with Google')).toBeOnTheScreen();
    expect(screen.queryByRole('alert')).toBeNull();
  });

  test.each([
    ['Google fails', () => googleSignIn.mockRejectedValueOnce(new Error('secret detail'))],
    [
      'the server says no',
      () => googleSignIn.mockResolvedValueOnce({ type: 'success', data: { idToken: 'nobody' } }),
    ],
  ])('says so when %s', async (_, fail) => {
    await render(<App />);
    fail();
    await press('Sign in with Google');
    expect(await screen.findByRole('alert')).toHaveTextContent(
      "Google sign-in didn't work. Please try again.",
    );
  });

  test('an expired login goes back to sign-in and is forgotten', async () => {
    await SecureStore.setItemAsync('token', 'ada');
    server.expired = true;
    await render(<App />);
    expect(await signInPage()).toBeOnTheScreen();
    expect(await SecureStore.getItemAsync('token')).toBeNull();
  });

  test('signs out without a connection', async () => {
    await openSignedIn();
    server.down = true;
    await signOut();
    expect(await SecureStore.getItemAsync('token')).toBeNull();
    expect(GoogleSignin.signOut).toHaveBeenCalled();
  });

  test('the next person on this phone sees nothing of the last one', async () => {
    server.say(server.people.ada, 'user', 'My private chat');
    server.people.ada.weeks = [{ plan: makePlan(MONDAY), checks: [] }];
    await openSignedIn();
    expect(await screen.findByText('My private chat')).toBeOnTheScreen();
    await user.type(screen.getByLabelText('Message'), 'Half-written secret');
    await press('My Plan', 'tab');
    expect(await screen.findByText('Upper body')).toBeOnTheScreen();

    await signOut();
    await signIn('bob');
    const everywhere = { includeHiddenElements: true };
    expect(await screen.findByText('What does your week look like?')).toBeOnTheScreen();
    expect(await screen.findByText('No plan yet', everywhere)).toBeOnTheScreen();
    for (const text of ['My private chat', 'Upper body']) {
      expect(screen.queryByText(text, everywhere)).toBeNull();
    }
    expect(screen.queryByDisplayValue('Half-written secret', everywhere)).toBeNull();
  });
});

describe('account and privacy', () => {
  test('nothing can be sent before AI coaching is allowed', async () => {
    server.people.ada.aiConsent = false;
    await openSignedIn();
    expect(await screen.findByText('Allow AI coaching?')).toBeOnTheScreen();
    expect(screen.getByText(/OpenRouter/)).toBeOnTheScreen();
    expect(screen.queryByLabelText('Message')).toBeNull();
    await press('Allow AI coaching');
    await type('Hello');
    expect(await screen.findByText('You said: Hello')).toBeOnTheScreen();
  });

  test('AI coaching can be turned off, and old messages stay', async () => {
    server.say(server.people.ada, 'assistant', 'Earlier answer');
    await openSignedIn();
    await screen.findByLabelText('Message');
    await press('Account');
    await fireEvent(await screen.findByLabelText('AI coaching'), 'valueChange', false);
    await waitFor(() => expect(server.people.ada.aiConsent).toBe(false));
    await press('Done');
    expect(await screen.findByText('Allow AI coaching?')).toBeOnTheScreen();
    expect(screen.getByText('Earlier answer')).toBeOnTheScreen();
    expect(screen.queryByLabelText('Message')).toBeNull();
  });

  test('weekly plans can be turned off, and only show with AI coaching', async () => {
    await openSignedIn();
    await press('Account');
    const weekly = await screen.findByLabelText('Weekly plans');
    expect(weekly).toHaveProp('value', true);
    await fireEvent(weekly, 'valueChange', false);
    await waitFor(() => expect(server.people.ada.weeklyPlans).toBe(false));
    await waitFor(() => expect(screen.getByLabelText('Weekly plans')).toHaveProp('value', false));
    expect(server.people.ada.aiConsent).toBe(true);
    await fireEvent(screen.getByLabelText('AI coaching'), 'valueChange', false);
    await waitFor(() => expect(screen.queryByLabelText('Weekly plans')).toBeNull());
  });

  test('asks again if it was turned off on another device', async () => {
    await openSignedIn();
    await screen.findByLabelText('Message');
    server.people.ada.aiConsent = false;
    await type('Hello');
    expect(await screen.findByText('Allow AI coaching?')).toBeOnTheScreen();
    expect(server.people.ada.messages).toEqual([]);
  });

  test('the account is deleted only after confirming', async () => {
    await openSignedIn();
    await press('Account');
    expect(await screen.findByText('ada@example.com')).toBeOnTheScreen();
    await press('Delete account');
    expect(server.people.ada).toBeDefined();
    await choose('Delete account');
    expect(await signInPage()).toBeOnTheScreen();
    expect(server.people.ada).toBeUndefined();
    expect(await SecureStore.getItemAsync('token')).toBeNull();
    expect(GoogleSignin.revokeAccess).toHaveBeenCalled();
  });

  test('an account that could not be deleted is still there', async () => {
    await openSignedIn();
    await press('Account');
    await press('Delete account');
    server.down = true;
    await choose('Delete account');
    expect(await screen.findByRole('alert')).toHaveTextContent(/Can't reach Apex/);
    expect(await SecureStore.getItemAsync('token')).toBe('ada');
    expect(GoogleSignin.revokeAccess).not.toHaveBeenCalled();
  });

  test('a bad answer can be reported', async () => {
    server.say(server.people.ada, 'user', 'Hi');
    server.say(server.people.ada, 'assistant', 'Bad advice');
    await openSignedIn();
    await press('Report this answer');
    await choose('It could hurt someone');
    expect(await screen.findByText('Reported. Thank you.')).toBeOnTheScreen();
    const [, answer] = server.people.ada.messages;
    expect(server.people.ada.reports).toEqual([{ messageId: answer.id, reason: 'unsafe' }]);
  });

  test('the policy and contact address can be opened', async () => {
    const open = jest.spyOn(Linking, 'openURL').mockResolvedValue(true);
    await render(<App />);
    await press('Privacy policy', 'link');
    expect(open).toHaveBeenLastCalledWith('http://server/privacy');
    await signIn();
    await press('Account');
    await press('Contact us', 'link');
    expect(open).toHaveBeenLastCalledWith('mailto:help@example.com');
  });
});

describe('chat', () => {
  test('a draft is saved with one tap and appears in My Plan', async () => {
    const plan = makePlan(MONDAY, 'draft');
    server.onSend = (me, text) => {
      server.say(me, 'user', text);
      if (text.startsWith('Yes')) {
        plan.status = 'active';
        me.weeks = [{ plan, checks: [] }];
        server.say(me, 'assistant', 'Saved.');
      } else {
        server.say(me, 'assistant', 'Shall I save this?', plan);
      }
    };
    await openSignedIn();
    await type('Plan my week');
    expect(await screen.findByText('Shall I save this?')).toBeOnTheScreen();
    expect(screen.getByText('Draft, not saved yet')).toBeOnTheScreen();
    expect(screen.getByText(/3 × 30 sec\s+Plank/)).toBeOnTheScreen();
    expect(screen.getByLabelText('Message')).toHaveDisplayValue('');

    await press('Save this plan');
    expect(await screen.findByText('Saved.')).toBeOnTheScreen();
    expect(screen.queryByRole('button', { name: 'Save this plan' })).toBeNull();
    await press('Open My Plan');
    expect(await screen.findByRole('header', { name: 'Monday' })).toBeOnTheScreen();
    expect(await row(/Chest press/)).not.toBeChecked();
  });

  test('a draft that came by itself is there when the app opens, and can be saved', async () => {
    const plan = makePlan(NEXT_MONDAY, 'draft');
    server.say(server.people.ada, 'assistant', "Here's next week. How did this one feel?", plan);
    server.onSend = (me, text) => {
      server.say(me, 'user', text);
      plan.status = 'active';
      server.say(me, 'assistant', 'Saved.');
    };
    await openSignedIn();
    expect(await screen.findByText(/How did this one feel/)).toBeOnTheScreen();
    await press('Save this plan');
    expect(await screen.findByText('Saved.')).toBeOnTheScreen();
    expect(plan.status).toBe('active');
  });

  test('a message that could not be sent is given back', async () => {
    await openSignedIn();
    server.down = true;
    await type('Plan my week');
    expect(await screen.findByRole('alert')).toHaveTextContent(/Can't reach Apex/);
    expect(screen.getByLabelText('Message')).toHaveDisplayValue('Plan my week');

    server.down = false;
    await press('Send');
    expect(await screen.findByText('You said: Plan my week')).toBeOnTheScreen();
    expect(screen.queryByRole('alert')).toBeNull();
  });

  test('an answer still arrives when the connection drops while waiting', async () => {
    await openSignedIn();
    const { ada } = server.people;
    server.onSend = (me, text) => {
      server.say(me, 'user', text);
      me.answering = true;
      throw new TypeError('Network request failed');
    };
    await type('Plan my week');
    expect(await screen.findByText(/Thinking/)).toBeOnTheScreen();
    expect(screen.queryByRole('alert')).toBeNull();
    expect(screen.getAllByText('Plan my week')).toHaveLength(1);

    ada.answering = false;
    server.say(ada, 'assistant', 'Here it is.');
    expect(await screen.findByText('Here it is.', {}, { timeout: 5000 })).toBeOnTheScreen();
    expect(screen.queryByText(/Thinking/)).toBeNull();
  });

  test('older messages load when scrolling up', async () => {
    for (let i = 1; i <= 8; i++) server.say(server.people.ada, 'user', `Message ${i}`);
    await openSignedIn();
    expect(await screen.findByText('Message 8')).toBeOnTheScreen();
    expect(screen.queryByText('Message 3')).toBeNull();
    await fireEvent(screen.getByText('Message 4'), 'endReached');
    expect(await screen.findByText('Message 1')).toBeOnTheScreen();
    expect(screen.getAllByText(/^Message \d$/)).toHaveLength(8);
  });
});

describe('my plan', () => {
  async function openPlan() {
    server.people.ada.weeks = [
      { plan: makePlan(MONDAY), checks: [] },
      { plan: makePlan(NEXT_MONDAY), checks: [] },
    ];
    await openSignedIn();
    await press('My Plan', 'tab');
    await screen.findByRole('header', { name: 'Monday' });
  }

  test('exercises and classes can be ticked and unticked', async () => {
    await openPlan();
    const [week] = server.people.ada.weeks;
    await user.press(await row('3 × 8 Chest press'));
    expect(await row('3 × 8 Chest press')).toBeChecked();
    expect(await row('3 × 30 sec Plank')).not.toBeChecked();
    await user.press(await row(/^Dance class/)); // has no exercises, so one check for it all
    await waitFor(() =>
      expect(week.checks).toEqual([
        { sessionId: `lift-${MONDAY}`, exerciseId: 'press' },
        { sessionId: `dance-${MONDAY}`, exerciseId: null },
      ]),
    );
    await user.press(await row('3 × 8 Chest press'));
    expect(await row('3 × 8 Chest press')).not.toBeChecked();
    await waitFor(() => expect(week.checks).toHaveLength(1));
  });

  test('a check mark that could not be saved is taken back', async () => {
    await openPlan();
    server.down = true;
    await user.press(await row('3 × 8 Chest press'));
    expect(await screen.findByRole('alert')).toHaveTextContent(/Can't reach Apex/);
    expect(await row('3 × 8 Chest press')).not.toBeChecked();
  });

  test('quick taps reach the server in order, even if the first is slow', async () => {
    await openPlan();
    server.requests = [];
    server.nextDelay = 800;
    const press = await row('3 × 8 Chest press');
    for (let i = 0; i < 3; i++) await user.press(press);
    const path = `/checks/lift-${MONDAY}?exerciseId=press`;
    await waitFor(() =>
      expect(server.requests).toEqual([`PUT ${path}`, `DELETE ${path}`, `PUT ${path}`]),
    );
    expect(press).toBeChecked();
  });

  test('next week can be looked at', async () => {
    await openPlan();
    await press('Next week');
    expect(await screen.findByRole('header', { name: 'Next week' })).toBeOnTheScreen();
    expect(screen.getByText('Jan 4 to Jan 10')).toBeOnTheScreen();
    expect(screen.queryByRole('checkbox', { name: /Chest press/ })).toBeNull(); // folded away
    await press(/^Upper body/);
    expect(await row(/Chest press/)).toBeOnTheScreen();
  });

  test('last week can be ticked late, and this week is still shown first', async () => {
    const last = { plan: makePlan('2026-12-21'), checks: [] };
    server.people.ada.weeks = [last, { plan: makePlan(MONDAY), checks: [] }];
    await openSignedIn();
    await press('My Plan', 'tab');
    expect(await screen.findByRole('header', { name: 'Monday' })).toBeOnTheScreen();
    await press('Last week');
    expect(await screen.findByRole('header', { name: 'Last week' })).toBeOnTheScreen();
    expect(screen.queryByText('No plan for this week yet')).toBeNull();
    expect(screen.queryByText('Earlier this week')).toBeNull();
    await user.press(await row(/^Dance class/));
    await waitFor(() =>
      expect(last.checks).toEqual([{ sessionId: 'dance-2026-12-21', exerciseId: null }]),
    );
  });

  test('with only last week saved, it says to plan this one', async () => {
    server.people.ada.weeks = [{ plan: makePlan('2026-12-21'), checks: [] }];
    await openSignedIn();
    await press('My Plan', 'tab');
    expect(await screen.findByText('No plan for this week yet')).toBeOnTheScreen();
    expect(await row(/^Dance class/)).toBeOnTheScreen();
    await press('Go to Chat');
    expect(await screen.findByRole('header', { name: 'Chat' })).toBeOnTheScreen();
  });

  test('a chosen week is forgotten the next day', async () => {
    jest.setSystemTime(new Date(2027, 0, 3, 9)); // Sunday
    server.people.ada.weeks = [
      { plan: makePlan(MONDAY), checks: [] },
      { plan: makePlan(NEXT_MONDAY), checks: [] },
    ];
    await openSignedIn();
    await press('My Plan', 'tab');
    await press('Next week');
    await press('This week');
    jest.setSystemTime(new Date(2027, 0, 4, 9));
    await press('Chat', 'tab');
    await press('My Plan', 'tab');
    expect(await screen.findByRole('header', { name: 'Monday' })).toBeOnTheScreen();
  });

  test('a rest day says what is next', async () => {
    jest.setSystemTime(new Date(2026, 11, 29, 9)); // Tuesday
    server.people.ada.weeks = [{ plan: makePlan(MONDAY), checks: [] }];
    await openSignedIn();
    await press('My Plan', 'tab');
    expect(await screen.findByText('Rest day')).toBeOnTheScreen();
    expect(screen.getByText('Next up: Dance class on Wednesday.')).toBeOnTheScreen();
    expect(screen.getByRole('header', { name: 'Earlier this week' })).toBeOnTheScreen();
  });
});
