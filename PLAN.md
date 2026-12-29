# Apex V1

You describe your lifestyle in a chat, an agent proposes a weekly workout plan,
and the plan is saved only after you say yes. You then tick off each exercise.

## V1
- Google sign-in
- Chat page: describe your week, review the draft, approve it
- My Plan page: today's checklist first, the rest of the week below
- One check mark per exercise; one per session for dance and cardio
- Agent tools: `update_profile`, `propose_plan`, `save_plan`
- Recommendations come from the model's own knowledge, so V1 cites no sources
- The backend checks each draft, for example for a rest day and for no heavy leg
  workout the day before dance, sports or HIIT

## Build order
1. [x] Project, plan format and database
2. [x] Agent and its three tools, tested from the terminal
3. [x] FastAPI server with a chat endpoint
4. [x] Google sign-in
5. [x] App pages, with endpoints for the plan, check marks and chat history
6. [x] Tests, including that users can't see each other's data

## Launch on the App Store (approved December 28, 2026)
V1 stays as it is. These steps add what Apple requires and what real users need.
"You" marks what only Ayush can do.

1. [x] **Permanent database.** Accounts and plans are kept in Atlas, so they
   survive a restart. The app has its own database user and database, `apex_v1`.
2. [ ] **Safer coaching.** Save a lift without a weight when the user didn't give
   one, and never save a guess as fact. Tell people to see a professional about
   pain or a medical condition.
3. [ ] **Account and privacy in the app**
   - Delete my account, which removes everything stored about the person
   - Before the first chat, say that messages and fitness details go to an
     outside AI service, and ask permission. It can be withdrawn later.
   - A privacy policy, drafted for you to approve and put online, with a link to it
     and a contact address in the app
   - A way to report a bad answer
4. [ ] **Limits.** A daily message limit per person and a monthly spending cap at
   OpenRouter, because every message costs money.
5. [ ] **Server online.** Host it at a secure web address with its own settings,
   database backups and an alert when it fails. Point the app at it.
   - No `.env` file in production. That file is only for running on a Mac.
   - The database address and OpenRouter key come from the host's secret store
     or a vault. Never put them in a ConfigMap, the code or the deployed image.
   - Ordinary settings, such as the model name, come from the host's settings or
     a ConfigMap.
   - Production gets its own OpenRouter key with a spending limit, and its own
     database user that can only reach the production database.
   - Docker packages the server and Kubernetes runs it. The files are ready in
     `deploy/` and tested on minikube.
   - Run one copy until "whose message is being answered" moves from the server's
     memory to the database.
   - You: choose the cluster and a web address, and approve the cost.
6. [ ] **Sign in with Apple.** Apple requires a private option next to Google.
   Deleting an account must also cancel its Apple sign-in.
   You: join the Apple Developer Program ($99 a year). Start early, since approval
   can take time.
7. [ ] **Google sign-in for everyone.** You: publish the consent screen in Google
   Cloud, which needs the privacy policy link.
8. [ ] **Real iPhone, then TestFlight.** Test on your phone, then with a few
   friends for at least one full training week, and fix what they find.
9. [ ] **App Store page.** Name, description, screenshots, privacy answers, age
   rating, and a demo account for Apple's reviewers.
   You: approve the text and the privacy policy.
10. [ ] **Submit.** Keep the server running during the review. You: press Submit.

To decide:
- **Name:** check that "Apex" is available before step 6. The bundle ID
  `com.ayushdj.apex` can't change once the app is on the App Store.
- **Price:** free at first is simplest. Charging means adding Apple's in-app
  purchases.
- **Minimum age**, which affects the age rating and the privacy policy.

Apple's rules were checked on December 28, 2026. Check them again before step 9:
https://developer.apple.com/app-store/review/guidelines/

## V2
- Trusted sources in MongoDB, an import job, Atlas Vector Search and a
  `search_guidelines` tool
- Adjusting the plan based on what was actually done
- Syncing health data, such as Apple Watch workouts
- Automatic weekly plans: a weekly job drafts next week from the check marks and
  health data. The user still approves it before it becomes active.
- Session subtypes, such as running, cycling and swimming under cardio
- Meals

## Decisions
- **Model:** OpenRouter, starting with `qwen/qwen4-35b-a3b`. Step 2 was tested on
  `qwen3.5` and `gpt-oss:20b` running locally.
- **Database:** MongoDB Atlas for everything. No ChromaDB.
- **Nothing hard-coded:** content lives in the database; settings and keys live
  in environment settings
- **Plan changes:** the agent sends only the days that change, and the backend
  keeps the rest. Small models rewrote other days when asked for a whole week.
  It also writes weekdays, not dates, because one put dance on the wrong days.
- **Session types:** nine broad ones, with the title giving the detail
- **Signing in:** Google proves who someone is, then the server gives the device
  its own random token. Only a hash of it is stored, and signing out deletes it.
  People are matched by Google's permanent ID, never by email.
- **App:** Expo phone app with a Python backend. It uses Expo 55, the newest
  version that works with Xcode 26.2.
