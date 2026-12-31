# Money Tracker

A single-page monthly income, expense and asset tracker. The site is static
(one `index.html`) and uses **AWS** for login and storage:

- **Login:** Amazon Cognito User Pool (email + password, email verification code, password reset)
- **Database:** Amazon DynamoDB, two tables (transactions, assets)
- **API:** API Gateway HTTP API + AWS Lambda, protected by a Cognito JWT authorizer

Signing in is required on every device. There is no offline/local-only mode.

## Files

| File | Purpose |
|---|---|
| `index.html` | The whole front end: screens, styles and logic |
| `backend/template.yaml` | AWS SAM template: API Gateway + Lambda + DynamoDB + Cognito JWT authorizer |
| `backend/lambda/handler.py` | Lambda function that reads/writes the tables for the signed-in user |
| `backend/test_handler.py` | Local unit tests for the Lambda (no AWS needed) |
| `backend/README.md` | Step-by-step AWS setup guide and API contract |
| `manifest.json` | PWA metadata for Add to Home Screen |
| `sw.js` | Offline app-shell cache |
| `icon-*.png`, `apple-touch-icon.png` | App icons |

## 1. Set up AWS

Follow **`backend/README.md`**. In short:

1. Create (or reuse) a **Cognito User Pool** with an **App Client** that has no
   client secret and allows `ALLOW_USER_PASSWORD_AUTH` and `ALLOW_REFRESH_TOKEN_AUTH`.
2. Deploy `backend/template.yaml` with the AWS SAM CLI, passing your
   `UserPoolId` and `AppClientId`. The stack outputs the `ApiUrl` to use.
3. Put the four values (Region, User Pool ID, App Client ID, API URL) into
   `BUILT_IN` in `index.html`, or enter them once in the app's **Settings** dialog.

## 2. Try it locally

```powershell
cd "D:\New folder (2)\moneymanager"
python -m http.server 8080
```

Open <http://127.0.0.1:8080>, create an account, confirm the email code, sign in,
add a transaction and refresh the page.

## 3. Deploy

Deploy `index.html` plus the icons, `manifest.json` and `sw.js` to any static host
(Netlify, Vercel, S3 + CloudFront, AWS Amplify Hosting). No build step is needed.
No Supabase project or SQL file is used any more.

## 4. Daily use

- Choose a month with the arrows or the month picker.
- Add income or expenses with the form.
- Delete an entry with its ✕ button.
- Add stocks, mutual funds and other assets under **Investments & assets**.
- Download the selected month as a real `.xlsx` file.
- Settings → currency symbol changes the display symbol; the sun/moon button
  switches themes; the eye button blurs all amounts.

## 5. Security and privacy

- Login is handled by Amazon Cognito; the browser never stores a password.
- Every API request carries the Cognito ID token and API Gateway verifies it.
  The Lambda uses only the token's `sub` claim as the user id, so one user cannot
  read or change another user's rows.
- The browser only holds public identifiers (region, User Pool ID, App Client ID,
  API URL). Never put AWS secret keys or a Cognito App Client secret in `index.html`.
- Cloud sessions sign out automatically after 10 minutes without activity.
- Category and note text is HTML-escaped before display.
- Input limits: categories 40 chars, notes 200 chars, asset names 60 chars,
  symbols 20 chars; amounts must be positive and within the database limit.
- Delete asks for confirmation first.

## 6. Notes

- **Old Supabase data does not move automatically.** Rows/users in the old
  Supabase project stay there. Download anything you need before switching.
- Old rows saved in this browser's localStorage (`mt.tx.v1`) are not uploaded
  automatically either. Use the Excel button on the old version first if needed.
- The service worker only runs on `https://`, `localhost` or `127.0.0.1`.
- The Raleway webfont is loaded from Google Fonts.
