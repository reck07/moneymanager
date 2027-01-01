# Money Tracker

A private monthly income, expense and asset tracker with the **same single-page
front end** as before, now running on **AWS Amplify (Gen 2)**:

| Layer | Service | How it is used |
|---|---|---|
| Hosting | **AWS Amplify Hosting** | Connected to this GitHub repo; every push to the branch builds and publishes `dist/` |
| Login | **Amazon Cognito** (via Amplify Auth) | Email + password sign-up/sign-in, email verification code, Google sign-in, forgot/reset password, sign-out |
| Database | **AWS AppSync + Amazon DynamoDB** (via Amplify Data) | `Transaction` and `Asset` models, owner-only access |
| Secrets | **Amplify secrets / SSM** | Google OAuth client ID and secret are stored outside the repo |

The design (layout, colours, fonts, spacing, buttons, charts) is unchanged.
The only visible additions are a **Continue with Google** button on the login
card and an **✎ edit** icon next to each transaction's ✕ delete icon.
Signing in is required; there is no offline/local-only mode.

---

## 1. What is in this repo

| Path | Purpose |
|---|---|
| `index.html` | The app UI and logic (calls `window.AWSBridge` for auth/data) |
| `src/aws-bridge.js` | Small wrapper around AWS Amplify Auth + Amplify Data; bundled into `dist/aws-bridge.js` |
| `amplify/backend.ts` | Amplify Gen 2 backend definition |
| `amplify/auth/resource.ts` | Cognito User Pool: email login, verification code, Google provider, callback URLs |
| `amplify/data/resource.ts` | AppSync GraphQL schema: `Transaction` and `Asset`, owner-only authorization |
| `amplify.yml` | Amplify Hosting build spec: deploys backend, then builds `dist/` |
| `scripts/build.mjs` | Bundles the bridge with esbuild and copies the static files into `dist/` |
| `scripts/serve.mjs` | Local preview server for `dist/` |
| `tests/backend-config.test.mjs` | Static tests for auth, authorization, build spec and frontend wiring |
| `manifest.json`, `sw.js`, icons | PWA files (service worker cache `money-tracker-v12`) |

`amplify_outputs.json` and `dist/` are generated — they are git-ignored on purpose.

---

## 2. Prerequisites

- An AWS account with access to **Amplify Hosting** (permission to create
  Cognito, AppSync, DynamoDB, IAM and SSM resources).
- This repository on GitHub (`reck07/moneymanager`).
- **Node.js 20 or newer** (Node 22/24 recommended).
- A **Google Cloud** project where you can create an OAuth client.

---

## 3. One-time setup (do these in order)

### Step A — Create the Google OAuth client

1. Google Cloud Console → **APIs & Services → OAuth consent screen**: configure
   an External consent screen (app name, support email, developer email).
2. **APIs & Services → Credentials → Create credentials → OAuth client ID**.
3. Application type: **Web application**. Name it e.g. `Money Tracker`.
4. Leave the origins/redirect URIs for now — you will add them in Step D using
   the Cognito domain that Amplify creates.
5. Copy the **Client ID** and **Client secret**.

### Step B — Store the Google credentials as secrets (never in git)

The backend reads them as `GOOGLE_CLIENT_ID` and `GOOGLE_CLIENT_SECRET` via
`secret()` in `amplify/auth/resource.ts`.

- **For Amplify Hosting (branch environments):** in the Amplify console open
  your app → **Hosting → Secrets** (in some console versions: **App settings →
  Secrets**), choose the branch environment (`master`), and add
  `GOOGLE_CLIENT_ID` and `GOOGLE_CLIENT_SECRET`.
- **For local sandbox development:**

  ```powershell
  npx ampx sandbox secret set GOOGLE_CLIENT_ID
  npx ampx sandbox secret set GOOGLE_CLIENT_SECRET
  ```

### Step C — Connect the GitHub repo to Amplify Hosting

1. AWS Amplify console → **Create new app** → **Host your existing code** →
   **GitHub** → authorize Amplify → choose `reck07/moneymanager` and branch
   `master`.
2. Amplify detects `amplify.yml` (Gen 2 fullstack build). Keep the default
   build settings and confirm. Node 20+ is selected automatically.
3. The first build will run `npx ampx pipeline-deploy` (creates the Cognito
   User Pool, AppSync API, DynamoDB tables) and then `npm run build` (publishes
   `dist/`). It may fail Google sign-in at first until the callback URL is set
   in Step D — that is expected.
4. Copy your app domain from the Amplify console, e.g.
   `https://master.d1234abcdefg.amplifyapp.com/`.

### Step D — Point Cognito and Google at your real URLs

1. In `amplify/auth/resource.ts`, replace
   `https://master.YOUR_AMPLIFY_APP_ID.amplifyapp.com/` in **both**
   `callbackUrls` and `logoutUrls` with your real Amplify domain (keep the
   trailing `/`; keep `http://localhost:8080/` for local development; add any
   custom domain you attach).
2. Commit and push. Amplify rebuilds and updates the Cognito app client.
3. Open `https://<your-amplify-domain>/amplify_outputs.json` in a browser and
   find `auth.oauth.domain` (for example
   `abc123def456.auth.ap-south-1.amazoncognito.com`).
4. In Google Cloud Console → your OAuth client:
   - **Authorized JavaScript origins:** `https://<auth.oauth.domain>`
   - **Authorized redirect URIs:** `https://<auth.oauth.domain>/oauth2/idpresponse`
   - Save.
5. In the Amplify console, trigger a redeploy if the secrets or callback URLs
   changed after the last build (push a commit or use *Redeploy this version*).

### Step E — Test

Open the Amplify URL and check each flow:

1. **Create account** with an email + strong password → receive the 6-digit
   code email from Cognito (check spam for the default sender) → **Confirm
   email** → **Sign in**.
2. **Continue with Google** → Google consent → returned to the app signed in.
3. Add an expense, an income and an asset; edit a transaction with ✎; delete a
   transaction with ✕; refresh the page — records persist in DynamoDB.
4. **Forgot password?** → reset code by email → set a new password → sign in.
5. **Data isolation:** sign in as a second user (e.g. a Google account) and
   confirm none of the first user's rows appear.
6. Sign out and confirm the app returns to the login card.

---

## 4. Local development

```powershell
npm install
npx ampx sandbox        # deploys a personal dev backend, writes amplify_outputs.json
npm run build           # bundles src/aws-bridge.js and copies files into dist/
npm run serve           # http://localhost:8080
```

`npx ampx sandbox` needs AWS credentials in your environment (e.g.
`aws configure` / `AWS_PROFILE`). It creates a separate sandbox backend; secrets
for it are set with `npx ampx sandbox secret set ...` (see Step B).
Use `npm run sandbox:once` for a one-shot sandbox deploy/cleanup cycle.

Other commands:

```powershell
npm test                # static checks (no AWS needed)
npm run typecheck       # TypeScript check of amplify/**/*.ts
```

---

## 5. How the app talks to AWS

`src/aws-bridge.js` exposes `window.AWSBridge`:

- **Auth:** `signIn`, `signUp`, `confirmSignUp`, `resendCode`, `forgotPassword`,
  `resetPassword`, `signOut`, `signInWithGoogle`, `currentSession`,
  `onAuthEvent` — all thin wrappers around `aws-amplify/auth` (Cognito).
- **Data:** `listTransactions(from, to)`, `createTransaction`,
  `updateTransaction`, `deleteTransaction`, `listAssets`, `createAsset`,
  `deleteAsset` — all use `generateClient().models.Transaction/Asset`
  (AppSync GraphQL → DynamoDB).
- **Config:** on load it fetches `./amplify_outputs.json` (generated by the
  Amplify backend deploy) and calls `Amplify.configure(outputs)`. If the file is
  missing, the login card shows a clear "AWS backend is not configured" message.
- **Tokens:** managed by Amplify Auth in browser storage; `index.html` never
  reads, stores or logs ID/access/refresh tokens and never holds AWS keys or
  client secrets. Amplify refreshes tokens automatically before expiry.
- **Google:** `signInWithRedirect({ provider: 'Google' })` sends the browser to
  the Cognito Hosted UI → Google → back to the app. The `enable-oauth-listener`
  module completes the code exchange on return and the bridge emits a
  `signedIn` event; the app then loads the user's records. Sign-out revokes
  tokens globally when possible and always clears the local session.

### Data model and access control

DynamoDB tables are generated by Amplify Data. Each item has an `owner` field
that AppSync fills from the verified Cognito JWT (`sub`) — the client never
sends a user id.

```ts
Transaction { id, date, type, category, amount, note, created_at }  // allow.owner()
Asset       { id, kind, name, symbol, units, buy_price, current_price, note, created_at } // allow.owner()
```

Both models use **only** `allow.owner()` (full CRUD restricted to the owner),
and the API's default authorization mode is `userPool` — there is no API key and
no "any authenticated user" rule. Update/delete requests for another user's id
are rejected by AppSync's owner check.

---

## 6. Security notes

- Passwords are sent only to Cognito through Amplify Auth; the app never stores
  them. Cognito enforces the password policy (minimum 8 characters, upper +
  lower + number + symbol by default).
- Email verification codes and password-reset codes are handled by Cognito.
- No AWS secret keys, Google client secret or database credentials exist in the
  repository or the browser bundle. The Google client secret lives in Amplify
  secrets and is only used by the Cognito backend.
- `amplify_outputs.json` contains only public identifiers (region, User Pool
  ID, App Client ID, API URL, Hosted UI domain), which are required by any
  browser app and are safe to serve.
- Sessions sign out automatically after 10 minutes without activity.
- Category and note text is HTML-escaped before display; amounts, dates and
  lengths are validated in the form and in the GraphQL schema types.
- Delete actions ask for confirmation first.
- The service worker never caches `amplify_outputs.json`, so a redeploy never
  pairs new front-end code with stale AWS settings.

---

## 7. Troubleshooting

| Symptom | Fix |
|---|---|
| Login card says "AWS backend is not configured" | The build did not produce `amplify_outputs.json`. Check the Amplify build log for the `ampx pipeline-deploy` step; locally run `npx ampx sandbox`. |
| Google sign-in shows `redirect_mismatch` | Add `https://<auth.oauth.domain>` and `https://<auth.oauth.domain>/oauth2/idpresponse` to the Google OAuth client (Step D). |
| Google sign-in returns "redirect URL not allowed" | `callbackUrls` in `amplify/auth/resource.ts` does not match the exact page URL (scheme, host, trailing slash). Update, push, retry. |
| Google sign-in fails with "invalid client" | `GOOGLE_CLIENT_ID` / `GOOGLE_CLIENT_SECRET` missing or wrong for this branch environment in Amplify console Secrets. |
| Verification email does not arrive | Check spam; the default Cognito sender is rate-limited — configure SES in the Cognito console for production. |
| Amplify build fails at `npm ci` | Make sure `package-lock.json` is committed (it is generated by `npm install`). |
| Build fails in `pipeline-deploy` | Confirm the Amplify app has a Gen 2 backend enabled and that the build role allows creating the resources; re-read the first error in the build log. |

Earlier versions of this app used Supabase or an API Gateway + Lambda + SAM
stack. Those backends are no longer referenced; old data in them (or old rows in
browser `localStorage`) is **not** migrated automatically. Export anything you
need from the old version before switching.
