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

## V2
- Trusted sources in MongoDB, an import job, Atlas Vector Search and a
  `search_guidelines` tool
- Adjusting the plan based on what was actually done
- Syncing health data, such as Apple Watch workouts
- Automatic weekly plans: a weekly job drafts next week from the check marks and
  health data. The user still approves it before it becomes active.
- Session subtypes, such as running, cycling and swimming under cardio
- Meals

## Later
- Sign in with Apple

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
