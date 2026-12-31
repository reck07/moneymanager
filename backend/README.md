# Money Tracker — AWS backend setup

The app uses four AWS pieces:

| Piece | Purpose |
|---|---|
| **Amazon Cognito User Pool** | Email + password login, email verification code, password reset |
| **API Gateway (HTTP API)** | Public HTTPS endpoint, checks the Cognito ID token on every request |
| **AWS Lambda** (`lambda/handler.py`) | Reads/writes the database for the signed-in user only |
| **Amazon DynamoDB** (2 tables) | Stores transactions and assets, keyed by `userId` + `id` |

`template.yaml` creates the last three (tables, Lambda, API Gateway + JWT authorizer).
You only need to give it an existing Cognito User Pool and App Client.

## 1. Cognito User Pool (create if you do not have one)

In AWS Console → **Cognito → User pools → Create user pool**:

- Sign-in options: **Email** (keep username = email).
- Password policy: at least 8 characters, with uppercase, lowercase and numbers.
- MFA: optional / off for now.
- Email verification: send email, verify email address.
- **App client**: create a **public client** (no client secret).
  - Authentication flows: enable **ALLOW_USER_PASSWORD_AUTH** and **ALLOW_REFRESH_TOKEN_AUTH**.
    (The app signs in directly with Cognito's `InitiateAuth` API; if `ALLOW_USER_PASSWORD_AUTH` is off,
    sign-in fails with `Unable to verify secret hash` / `USER_PASSWORD_AUTH flow not enabled`.)
- Note the **User Pool ID** (looks like `ap-south-1_AbCdEfGhI`),
  the **App Client ID**, and the **region**.

Cognito's built-in email sender is fine for testing (limited emails per day).
For production, attach Amazon SES under **Cognito → User pool → Messaging → Email**.

## 2. Deploy API Gateway + Lambda + DynamoDB

Prerequisites: [AWS CLI](https://docs.aws.amazon.com/cli/latest/userguide/getting-started-install.html)
and [AWS SAM CLI](https://docs.aws.amazon.com/serverless-application-model/latest/developerguide/install-sam-cli.html),
configured with `aws configure`.

Run this in the `backend` folder. Deploy it in the **same region as your Cognito User Pool**.

```powershell
cd backend
sam build
sam deploy --guided `
  --stack-name moneymanager `
  --parameter-overrides "UserPoolId=ap-south-1_XXXXXXXXX AppClientId=YOUR_APP_CLIENT_ID" `
  --capabilities CAPABILITY_IAM
```

Or interactively, just run `sam deploy --guided` and paste `UserPoolId` and `AppClientId`
when asked. After deploy, the stack **Outputs** show `ApiUrl`, for example:

```
https://abc123xyz.execute-api.ap-south-1.amazonaws.com/prod
```

## 3. Put the values in `index.html`

Either:

- **A (fastest):** open the app in a browser, click the gear icon **Settings**, and fill in
  Region, Cognito User Pool ID, App Client ID and API Gateway URL. The values are saved in that browser.
- **B (for every visitor):** edit `BUILT_IN` at the top of the `<script>` in `index.html`:

```js
const BUILT_IN = {
  region: 'ap-south-1',
  userPoolId: 'ap-south-1_XXXXXXXXX',
  clientId: 'YOUR_APP_CLIENT_ID',
  apiUrl: 'https://abc123xyz.execute-api.ap-south-1.amazonaws.com/prod'
};
```

These four values are public browser identifiers, not secrets. Never put AWS secret keys
or a Cognito App Client **secret** in this file. Then deploy `index.html` (plus icons,
`manifest.json`, `sw.js`) to Netlify or any static host.

## 4. Test

1. Open the site → **Create account** with your email and a password.
2. Enter the verification code from the Cognito email → **Confirm email**.
3. **Sign in** → add a transaction → refresh the page. It should still be there.
4. Sign out → the login screen returns.

## API contract (if you already have your own API Gateway/Lambda)

Every request sends `Authorization: Bearer <Cognito ID token>`. The backend must derive the
user id from the verified token (`sub`) and ignore any user id in the request.

| Method | Path | Request | Success response |
|---|---|---|---|
| GET | `/transactions?from=YYYY-MM-DD&to=YYYY-MM-DD` | — | `200` `[ {id, date, type, category, amount, note, created_at}, ... ]` |
| POST | `/transactions` | JSON `{id, date, type, category, amount, note, created_at}` | `201` with the saved item |
| DELETE | `/transactions/{id}` | — | `204` or `200` |
| GET | `/assets` | — | `200` `[ {id, kind, name, symbol, units, buy_price, current_price, note, created_at}, ... ]` |
| POST | `/assets` | JSON `{id, kind, name, symbol, units, buy_price, current_price, note, created_at}` | `201` with the saved item |
| DELETE | `/assets/{id}` | — | `204` or `200` |

- `type`: `income` or `expense`; `kind`: `stock`, `mutual_fund` or `asset`.
- Errors return a JSON body `{"error": "message"}` with status `400`/`401`/`404`/`409`.
- API Gateway must return CORS headers allowing the `authorization` and `content-type` headers.

If your existing backend uses different paths or fields, either adjust it to this contract or
send the details so the app can be matched to it.

## Local Lambda test (no AWS needed)

```powershell
python backend/test_handler.py
```

It exercises validation and user isolation with an in-memory fake DynamoDB table;
it does not need `boto3`.
