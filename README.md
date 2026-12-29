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
        pages/                SignIn, Chat and MyPlan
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
        models/             The six data formats, one file each
          common.py           Shared building blocks
          ...
        api/                The web server, built with FastAPI
          main.py             Starts the server and handles failures
          chat.py             Sending messages, and the chat history
          plans.py            Saved plans and check marks
          auth.py             Signing in and out, and GET /me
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

Every request except `/health` and signing in needs a token. To get one:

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

Set up the real database, once `backend/.env` is filled in:

    bash scripts/setup-db.sh

## Using a local model

Any service with OpenAI's chat API works. For Ollama, set `LLM_BASE_URL` to
`http://localhost:11434/v1`, `LLM_MODEL` to a model that supports tools, and
`OPENROUTER_API_KEY` to any text. Start Ollama with
`OLLAMA_CONTEXT_LENGTH=32768`, because a smaller context can cut the plan off.
