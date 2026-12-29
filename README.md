# Apex V1

A chat agent that drafts a weekly workout plan and saves it once you approve.
See [PLAN.md](PLAN.md) for the scope and build order.

## Run the app in the iPhone simulator

You need Xcode, Node and Docker, and `backend/.env` filled in (see Backend below).

1. Create an "iOS" client in the
   [Google Cloud console](https://console.cloud.google.com/auth/clients) with the
   bundle ID `com.ayushdj.apex`.
2. Copy `mobile/.env.example` to `mobile/.env` and fill in the client IDs.
3. Start the server, then the app in a second terminal. The first build takes a
   few minutes:

       bash scripts/serve.sh
       bash scripts/app.sh

After changing `mobile/.env` or `app.config.ts`, delete `mobile/ios` and run
`app.sh` again.

    mobile/
      App.tsx               Signed in or not, and the two tabs
      app.config.ts         Name, icon, bundle ID and native settings
      src/
        api.ts                Every request to the server
        google.ts             Google's sign-in window
        dates.ts              Days in the user's time zone
        theme.ts              Colors and the heading font
        pages/                SignIn, Chat, MyPlan and Account
        components/           Shared pieces, such as the week's barbell
      tests/
        app.test.tsx          Uses the whole app the way a person would
        server.ts             A stand-in for the backend. Update it when the API changes.

## Test everything

This runs the app's tests and the backend's. It needs Docker, for a temporary
database that is deleted afterwards. It never calls a model or Google:

    bash scripts/test.sh

For the app alone, run `npm test` and `npm run check` in `mobile/`.

`backend/tests/api/test_privacy.py` checks that users can't see or change each
other's data. It fails when a new page isn't covered, so add new ones there.

## Backend

    backend/
      app/
        agent/              The coach
          loop.py             Talks to the model until it answers the user
          prompt.md           The coach's instructions
          context.py          What the model is told each turn
          tools.py            The three tools, as described to the model
          run_tool.py         Runs the tools
          checks.py           Rules every draft must pass, such as a rest day
          llm.py              Calls the model
        database/           Reading and saving, one file per collection
          connection.py       Connection and uniqueness rules
          plans.py            Includes the approval check
          ...
        models/             The seven data formats, one file each
          common.py           Shared building blocks
          ...
        api/                The web server, built with FastAPI
          main.py             Starts the server and handles failures
          chat.py             Sending messages, the chat history and reports
          limits.py           Messages per person, and spending per month
          answering.py        One answer at a time for each person
          plans.py            Saved plans and check marks
          auth.py             Signing in and out
          account.py          Who is signed in, AI permission, deleting everything
          privacy.html        The privacy policy, shown at /privacy
          google.py           Checks sign-ins with Google
          dependencies.py     The database, model and user for each request
        chat.py             Terminal chat
        sign_in.py          Browser sign-in, for trying the API
        config.py           Settings from the environment
      tests/
    scripts/                Commands to run, listed below

Chat in the terminal. Copy `backend/.env.example` to `backend/.env` and add an
OpenRouter key first. If `MONGODB_URI` is empty, it uses a temporary database:

    bash scripts/chat.sh

Start the API, then try it in the browser at http://127.0.0.1:8000/docs:

    bash scripts/serve.sh

Every request except `/health`, `/privacy` and signing in needs a token. To get one:

1. Create a "Web application" client in the
   [Google Cloud console](https://console.cloud.google.com/auth/clients), with the
   JavaScript origins `http://localhost` and `http://localhost:8001`. Put its
   client ID in `GOOGLE_CLIENT_IDS` in `backend/.env`. No client secret is needed.
2. With the API running, run `bash scripts/sign-in.sh` in a second terminal, open
   http://localhost:8001 and sign in. The token is printed in the terminal.
3. At http://127.0.0.1:8000/docs, choose **Authorize** and paste the token.

The terminal chat needs no sign-in. Only this computer can reach the server for now.

Check how the real model behaves, such as not saving when you say "no". Run this
after changing the model or `prompt.md`:

    bash scripts/live-check.sh

Read the answers people reported:

    bash scripts/reports.sh

Set up the real database, once `backend/.env` is filled in:

    bash scripts/setup-db.sh

## Put the server online

Docker packages the server (`backend/Dockerfile`) and Kubernetes runs it (`deploy/`).
The package holds no `.env` file, settings or secrets.

    deploy/
      kustomization.yaml    Which package to run, and the ConfigMap's settings
      server.yaml           The server, as two pods, and its address inside the cluster
      namespace.yaml        Apex's own area, where nothing may run as root
    scripts/
      kubernetes-secrets.sh Asks for the two secrets and saves them in the cluster

### On AWS, with GitHub Actions

Every change merged to `main` is tested, built and started on one EC2 machine that
runs Kubernetes (k3s). If a test fails, nothing is deployed. If the new version doesn't
start, the old one keeps running and GitHub marks the run as failed.

    .github/workflows/deploy.yml  Tests, builds the Docker image and deploys it
    deploy/aws/
      stack.yaml                  Everything in AWS, created in one go
      address.yaml                The public https address
      render.py                   Fills in the image, address and your settings

Setting it up, once:

1. **Create the stack.** In AWS CloudFormation, in the same region as the Atlas cluster
   (us-east-1), create a stack named `apex` from `deploy/aws/stack.yaml`. For
   `GitHubSubject` use
   `repo:ayushdj@26289946/apex-v1@1515908717:ref:refs/heads/main`. This starts the
   monthly cost. Confirm the email AWS sends, or alerts won't arrive.
2. **Prepare the database and AI key.** In Atlas, create a database user that can only
   read and write `prod`, and under Network Access allow the stack's
   `IpAddress` output. In OpenRouter, create a new key with a spending limit. Don't
   reuse the ones in `backend/.env`.
3. **Save the two secrets.** In AWS Systems Manager > Parameter Store, add
   `/apex/MONGODB_URI` and `/apex/OPENROUTER_API_KEY`, both of type SecureString.
   They go from there to the server and never through GitHub.
4. **Choose the web address.** Point a domain, such as `api.example.com`, at
   `IpAddress` with an A record. The https certificate is then automatic.
5. **Add the settings in GitHub**, under Settings > Secrets and variables > Actions >
   Variables: `DOMAIN`, `GOOGLE_CLIENT_IDS`, `CONTACT_EMAIL`, and last `AWS_ROLE`, which
   is the stack's `GitHubRole` output. Until `AWS_ROLE` is there, only the tests run.
6. **Deploy.** In GitHub, under Actions > Test and deploy, press Run workflow. Then open
   `https://DOMAIN/health`.
7. Put `https://DOMAIN` in `EXPO_PUBLIC_API_URL` in `mobile/.env` and build the app
   again. Enter the same domain in the stack's `Domain` to get an email when the address
   stops answering.

Afterwards:

- After changing a secret, a GitHub variable or the stack, run the workflow again.
  Changing the stack can replace the machine, and the server is down until that run
  finishes. No data is lost, because it is all in Atlas.
- To go back to an older version, revert the change on `main`.
- For a terminal on the machine, use Connect > Session Manager in EC2. There is no SSH.

### On another cluster

Fill in `GOOGLE_CLIENT_IDS`, `CONTACT_EMAIL` and the image in
`deploy/kustomization.yaml`, check that `kubectl config current-context` names the right
cluster, then:

    bash scripts/kubernetes-secrets.sh
    kubectl apply -k deploy
    kubectl -n apex rollout status deployment/apex-server

For minikube, first run `docker build -t apex-server:1 backend` and
`minikube image load apex-server:1`. Then open http://localhost:8080/health after:

    kubectl -n apex port-forward service/apex-server 8080:80

### Package versions

`backend/requirements.lock` holds the exact package versions, so production runs
what was tested. To update them, run this in `backend`, then run every test:

    .venv/bin/pip install -U --upgrade-strategy eager -r requirements-dev.txt
    { echo "# The exact versions that were tested. To update them, see README.md."; .venv/bin/pip freeze; } > requirements.lock

## Using a local model

Any service with OpenAI's chat API works. For Ollama, set `LLM_BASE_URL` to
`http://localhost:11434/v1`, `LLM_MODEL` to a model that supports tools, and
`OPENROUTER_API_KEY` to any text. Start Ollama with
`OLLAMA_CONTEXT_LENGTH=32768`, because a smaller context can cut the plan off.
