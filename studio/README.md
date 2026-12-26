# The nightskill app

What people see is in [docs/app.md](../docs/app.md). This is how it is built.

| Part | Where | What it does |
| --- | --- | --- |
| Pages | `src` | React. The same pages for the desktop app, the web app and the demo |
| Desktop app | `desktop` | Electron. Starts the engine and keeps the AI key in the safe of the operating system |
| Engine | `../nightskill/studio` | Python. Watches, teaches and runs. It talks in lines of JSON over stdin and stdout |
| Account | `src/cloud.ts`, `firebase` | Firebase. The rules of the database and their tests |
| Numbers | `src/analytics.ts`, `analytics` | The list of what is counted, and a script that makes the PostHog dashboard |
| Flows to start with | `gallery.py` | Makes them and runs each one before it gets in |
| Store | `store` | Texts and pictures for the Microsoft Store |

## Try it

```bash
npm ci
npm run dev                # the web app; #/demo needs no account
npm test                   # the pages
npm --prefix firebase ci
npm --prefix firebase test # the database rules, with the Firebase emulator (needs Java)
npm run build && npm --prefix firebase run test:web   # signing in and starting a flow, in a real browser
```

The desktop app needs Python 3.12 and the engine first:

```bash
pip install "..[studio]" pyinstaller
npm run desktop
cd desktop && npm ci && python engine.py && npm start
```

The "studio" workflow packs it on Windows, Mac and Linux, starts each package and walks through it.

## Put it online

| What | How |
| --- | --- |
| Web app, docs and database rules | By itself, when one of them changes on main (Actions, "studio web"). Needs the secret `FIREBASE_SERVICE_ACCOUNT` |
| Numbers | The variable `POSTHOG_TOKEN`. Without it nothing is counted |
| The desktop app, for everybody | Actions, "studio", Run workflow on main with "release" ticked. The version is in `desktop/package.json` |
| Download buttons on the web page | "studio web" once more, after that release |
| Store package | `nightskill-store` in the last run of "studio". Its name in the Store is in `desktop/electron-builder.yml` |
| Dashboard | `POSTHOG_PROJECT=... POSTHOG_KEY=... node analytics/dashboard.mjs make`, and `week` for how the week went |
