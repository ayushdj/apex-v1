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

## Putting V1 online (approved December 28, 2026)
V1 is finished when the server is online and the app works with it. The App Store
launch is part of V2, and its steps carry on from these numbers.
"You" marks what only Ayush can do.

1. [x] **Permanent database.** Accounts and plans are kept in Atlas, so they
   survive a restart. The app has its own database user and database, `apex_v1`.
2. [x] **Safer coaching.** Save a lift without a weight when the user didn't give
   one, and never save a guess as fact. Tell people to see a professional about
   pain or a medical condition.
3. [x] **Account and privacy in the app**
   - Delete my account, which removes everything stored about the person
   - Before the first chat, say that messages and fitness details go to an
     outside AI service, and ask permission. It can be withdrawn later.
   - A privacy policy, drafted for you to approve and put online, with a link to it
     and a contact address in the app
   - A way to report a bad answer. `scripts/reports.sh` shows them.
   - You, before step 7: in `backend/coach/app/services/privacy.html`, fill in who runs Apex and
     the date, confirm the minimum age (the draft says 18) and remove the draft
     notice. Choose a contact address for `CONTACT_EMAIL`.
4. [x] **Limits.** Every message costs money, so there are limits per person
   (`DAILY_MESSAGES`), for everyone each month (`MONTHLY_BUDGET_USD`), and on the
   calls, length and time one message can use.
   You: set a monthly limit on the OpenRouter key too, as a backstop.
5. [ ] **Server online.** Host it at a secure web address with its own settings,
   database backups and an alert when it fails. Point the app at it.
   - No `.env` file in production. That file is only for running on a Mac.
   - The database address and OpenRouter key come from the host's secret store
     or a vault. Never put them in a ConfigMap, the code or the deployed image.
   - Ordinary settings, such as the model name, come from the host's settings or
     a ConfigMap.
   - Production gets its own OpenRouter key with a spending limit, and its own
     database user that can only reach the production database.
   - Docker packages the server, and Kubernetes (k3s) runs it on one EC2 machine in
     AWS. GitHub Actions tests and deploys every merge to `main`. The files are ready
     in `deploy/aws/` and `.github/`, and tested on a local k3s but not yet in AWS.
   - Two copies (pods) run at once and share the requests. If one stops, the other
     carries on while Kubernetes replaces it. Both are on one machine, so if the
     machine stops, Apex does too. Surviving that takes a second machine and an AWS
     load balancer, which can wait until there are enough users to justify the cost.
   - Backups: the free Atlas tier for now, which has none. Before step 10, move to
     Atlas Flex, which has daily ones ($8 to $30 a month).
   - You: create the AWS stack, which starts its cost, choose a web address and add
     the secrets. The steps are in README.md, under "Put the server online".

## V2
- Trusted sources the coach can look things up in (RAG). See below.
- [x] Adjusting the plan based on what was actually done. See below.
- Syncing health data, such as Apple Watch workouts
- [x] Automatic weekly plans. See below.
- Session subtypes, such as running, cycling and swimming under cardio
- Meals

### Adjusting plans
Built before the server goes online, since it needs nothing from AWS. When someone asks for
a new week, the coach sees what they ticked in the last four weeks, asks how it felt, and
drafts from that. They still approve every plan.

| What happened | Next week |
|---|---|
| All ticked, and it felt fine | One small step up, about 5 lb or 2.5 kg |
| All ticked, but it was hard | Same weight |
| Some exercises not ticked | Same weight for those |
| The same day is often left | The coach suggests another day |
| A whole week missed | Same weights, with nothing added to catch up |
| Two weeks or more missed | About 10% lighter |
| Something hurt | The pain rules apply, and nothing goes up |

- **Limit:** the server refuses a weight that goes up by more than 10% or one step,
  whichever is more, unless the person gave the number.
- **Not ticked isn't missed:** people forget, so the coach asks. Today, later days and days
  before the plan was saved never count as missed.
- **Late ticks:** My Plan also shows last week.
- **Before the launch:** have a qualified trainer review these steps. They come from general
  training knowledge.

### Automatic weekly plans
On Sunday from 4 pm, where the person is, the coach drafts their next week and leaves it in
the chat with a short message. It becomes their plan only if they approve it.

- **Who gets one:** people who allow AI coaching and have a saved plan for this week, but no
  plan or draft for the next. Someone who ignores a draft gets no more until they save a
  plan again, so people who have left cost nothing.
- **Off switch:** "Weekly plans" in Account. It's on by default.
- **What the job can't do:** save a plan, change a profile, draft another week, or raise a
  weight for someone who hasn't written that week. The server refuses all four.
- **How it runs:** Kubernetes starts it every hour on Sundays and Mondays (UTC), which covers
  every time zone. If a draft fails, the next runs try again, up to 3 times a person.
- **Cost:** it counts toward `MONTHLY_BUDGET_USD` and stops when that is used up.
- **Later:** a notification when the draft is ready, which needs the Apple Developer
  Program, and drafting from health data too.

### Trusted sources (RAG)
Today the coach answers from the AI model's own knowledge and cites nothing. In V2 it
gets a fourth tool, `search_guidelines`, which looks things up in sources we chose. The
coach can then base its advice on them and say where it came from.

**Adding sources, when they change**
1. You approve each source: its title, publisher, date, link and license.
2. An import job splits it into short passages and turns each one into numbers that stand
   for its meaning (an embedding).
3. The passages are saved in MongoDB, with a vector index in Atlas Vector Search.

**When someone chats**

4. The model calls `search_guidelines` with a question, such as "strength training for
   beginners over 50".
5. The server finds the few closest passages and gives them to the model with their source.
6. The coach answers from them, and the app shows the source with a link.

**When it looks something up:** the model decides, whenever it thinks a source could
improve its answer or plan. The person doesn't have to ask. Its rules give examples:
- **Look it up:** how often to train, how much rest is needed, how to add weight safely,
  or drafting a plan for someone who mentions a bad back.
- **No need:** changes to the person's own week, such as moving a workout, and small talk.

Each lookup takes time and one of the 8 model calls a message may use, so the rules also
set a limit, such as two per message.

**If nothing fits,** the coach says it found no trusted source and suggests checking with a
professional: a doctor or physiotherapist about pain or health, or a qualified trainer
about training. It doesn't guess an answer or make up a source.

**What goes in:** published guidelines on activity, strength, recovery, and pain or injury
warning signs. Start with a few good ones, such as the US Physical Activity Guidelines.

**What doesn't:** a person's own plans and check marks. The server can already find those
exactly by person and date, so they need no meaning-based search.

**Choices**
- **Search:** Atlas Vector Search, in the database we already have. No second database
  and nothing extra on the EC2 machine. The free tier allows 3 search indexes, and we
  need one.
- **Embeddings:** from an outside service, such as OpenRouter or Atlas itself. The search
  text goes there, so it must not hold personal details, and the privacy policy must name
  any new service.
- **No LangChain:** this is one more tool in the loop we have.

**Watch out for**
- **Licenses:** being free to read doesn't make a source free to use in a paid app. WHO
  publications, for example, are licensed for non-commercial use. Check each source,
  including the US guidelines, before importing it.
- **Safety:** the sources support the pain and health rules and never replace them.
- **Testing:** write about 20 real questions with the passage each should find, and check
  that answers match their sources before turning this on. Include questions that no
  source covers, which should lead to a professional. Also check that
  the model looks things up when it should, and not when it needn't.

To decide: the first sources, and who reviews them, ideally a qualified trainer or
physiotherapist.

### Free and paid
The basic coach is free. A subscription pays for coaching that keeps adapting.

| Free | Paid |
|---|---|
| Chat with the coach, up to a small daily limit | A much higher message limit |
| One active weekly plan | Next week's plan drafted automatically |
| Check marks and saved plans | Plans that adjust to what was actually done |
| | Apple Watch and health data |
| | Meals, once built |

- **Never paid:** safety advice about pain or health, privacy choices, deleting an
  account, and plans someone has already saved.
- **When:** launch free, and add the subscription once automatic and adapting plans work.
- **First:** ask the TestFlight testers which of these they would pay for.
- **What it takes:** Apple's in-app purchases, a server check of who has paid, and
  separate message limits for free and paid.
- **Covering the costs:** Apex is estimated to cost up to $950 a year. At $4.99 a month,
  with Apple keeping 15% (its small business rate, which you apply for), that takes about
  19 subscribers.

To decide: the price, the free message limit, and whether there is a free trial.

### Deployment
In V1, every merge to `main` goes straight to production. V2 separates publishing a
version from releasing it, so releases can follow a schedule, such as every quarter.

**Publish, on every merge**
1. You merge a change into `main`.
2. GitHub Actions runs all the tests.
3. If they pass, it builds a Docker image and gives it a version number, such as 1.4.0.
4. The image is stored in Amazon ECR, which is AWS's version of Artifactory. Production
   doesn't change.

**Release, when you choose**

5. In GitHub, you start the Release workflow by hand and enter the version you want.
6. GitHub signs in to AWS with its limited role and uses AWS Systems Manager to tell the
   EC2 machine to switch to that version. There is no SSH and no script to run on it.
7. Kubernetes pulls exactly that image from ECR and replaces the pods one at a time: it
   starts a new one, waits until it's healthy, removes an old one, then repeats.
8. If the new pods don't become healthy, the old ones keep running and GitHub marks the
   release as failed.
9. To go back, you run the same workflow with the previous version number.

GitHub keeps a record of who released which version and when.

**How the pods are replaced:** keep the rolling update that V1 uses.

| | Rolling update (chosen) | Blue-green |
|---|---|---|
| How it works | Starts one new pod, waits until it's healthy, removes an old one, and repeats | Starts a full second set of pods, then moves everyone over at once |
| Downtime | None in a local test: all 595 requests during an update worked | None expected |
| Memory | One extra pod during a release | Twice the pods, which is tight on a t3.small (2 GB) |
| Old and new together | Both answer requests for a short time | Only one answers at a time |
| Going back | Another rolling update to the old version | Faster, while the old set is still running |

Consider blue-green if Apex moves to a bigger machine, or needs to try a new version in
production before anyone uses it.

**What releasing on a schedule changes:**
- Database changes must work with the old and the new version, because both run during
  a rolling update and going back must stay possible.
- Each release holds more changes, so a problem is harder to trace than after a single
  merge. An urgent fix needs a way out that doesn't bring unfinished work with it.
- ECR keeps only the last 10 images today, so the version in production could be deleted
  before the next release. Released versions must be kept.
- The iPhone app is released separately, through the App Store, and people update it
  when they like. The server must keep working with older versions of the app.

To decide: the version numbers, how urgent fixes are released, and whether to try each
version on a separate test server first.

### Logging
Today each pod's log can only be read on the machine with `kubectl logs`, and it's gone
once the pod is replaced. V2 sends the logs of every pod to Grafana Cloud, where they can
be searched in one place and outlive the pods and the machine.

1. The pods keep writing their logs as they do now.
2. Grafana Alloy, a small collector running as one more pod, reads the logs of both.
3. It sends them over https to Grafana Cloud, which stores them.
4. You search the logs and see dashboards on Grafana's website.
5. Grafana emails you when errors go up, the AI service or database fails, or the monthly
   AI budget is nearly used up.

**Why Grafana Cloud:**

| | Grafana Cloud (chosen) | Grafana on our machine | Amazon CloudWatch |
|---|---|---|---|
| Who runs it | Grafana | We do | AWS |
| If our machine fails | Logs are safe | Logs can be lost with it | Logs are safe |
| Load on our machine | The collector only | Collector, storage and website, too much for 2 GB | A small agent |
| Cost | Free up to 50 GB of logs a month, kept 14 days | No fee, but likely a bigger machine | Pay for what is stored |
| Tied to AWS | No | No | Yes |

**Before any log leaves the machine:**
- Keep people's words and training details out of the logs. Two lines can hold some
  today: failed checks on a draft plan (`agent/loop.py`) and the start of an unexpected
  answer from the AI service (`agent/llm.py`).
- Give each request an ID, so one request can be followed without naming the person.
- Name Grafana in the privacy policy and the App Store privacy answers if the logs can
  still be linked to a person, for example by internet address.
- Keep the Grafana key in AWS Parameter Store, like the other secrets, and only let it
  add logs.
- Check that the collector fits in the machine's memory next to a rolling update.

To decide: whether 14 days is long enough. Keeping logs for 30 days starts at $19 a month.
Prices were checked on December 29, 2026.

### App Store launch
Starts once V2's deployment and logging work, so that releases are planned and errors
send an alert before real users arrive. "You" marks what only Ayush can do.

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
- **Features:** which of the V2 features above must be ready before the launch.
- **Name:** check that "Apex" is available before step 6. The bundle ID
  `com.ayushdj.apex` can't change once the app is on the App Store.
- **Price:** the plan is to launch free. See "Free and paid" above.
- **Minimum age**, which affects the age rating and the privacy policy.

Apple's rules were checked on December 28, 2026. Check them again before step 9:
https://developer.apple.com/app-store/review/guidelines/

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
- **Backend folders:** each service has its own folder in `backend/`, split into resources
  (the API), services (the logic), agents (one folder each) and repositories (the
  database). `coach` is the only one so far, and another can be added beside it.
- **Active people:** each user record keeps when they last used the app. A nightly job
  saves how many people were active that day and, on Mondays, that week. A week counts each
  person once, so it isn't the sum of its days.
- **App:** Expo phone app with a Python backend. It uses Expo 55, the newest
  version that works with Xcode 26.2.
