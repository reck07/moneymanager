import { defineAuth, secret } from '@aws-amplify/backend';

/**
 * Cognito User Pool.
 *
 * Email + password is the primary sign-in method. Google is added as an
 * external OAuth provider; the Google client secret is read from the Amplify
 * secret store (`GOOGLE_CLIENT_SECRET`) and never appears in the repo or the
 * browser bundle.
 *
 * BEFORE DEPLOYING:
 *
 *   1. Edit callbackUrls / logoutUrls below and replace the placeholder with
 *      your AWS Amplify Hosting URL, e.g.
 *      'https://master.<your-amplify-app-id>.amplifyapp.com/'
 *      (plus any custom domain you attach). Keep the localhost URL for local
 *      development.
 *   2. Store the Google OAuth client credentials as Amplify secrets (never in
 *      the repo):
 *        npx ampx sandbox secret set GOOGLE_CLIENT_ID
 *        npx ampx sandbox secret set GOOGLE_CLIENT_SECRET
 *      (for Amplify Hosting, add both names in the Amplify console for the
 *      branch environment under Secrets: Amplify console -> your app ->
 *      Hosting -> Secrets / App settings -> Secrets.)
 *   3. After the first deploy, open amplify_outputs.json and find the Cognito
 *      Hosted UI domain under auth.oauth.domain (the backend generates a
 *      unique domain automatically). In Google Cloud Console -> APIs &
 *      Services -> Credentials -> OAuth client (Web application), add:
 *        Authorized JavaScript origin: https://<auth.oauth.domain>
 *        Authorized redirect URI:      https://<auth.oauth.domain>/oauth2/idpresponse
 *      then redeploy if you changed the callback URLs.
 */
export const auth = defineAuth({
  loginWith: {
    email: {
      verificationEmailStyle: 'CODE',
      verificationEmailSubject: 'Your Money Tracker verification code',
      verificationEmailBody: (createCode) =>
        `Your Money Tracker verification code is ${createCode()}. Enter it in the app to verify your email address.`,
    },
    externalProviders: {
      google: {
        clientId: secret('GOOGLE_CLIENT_ID'),
        clientSecret: secret('GOOGLE_CLIENT_SECRET'),
        scopes: ['email', 'profile', 'openid'],
        attributeMapping: {
          email: 'email',
          givenName: 'given_name',
          familyName: 'family_name',
        },
      },
      callbackUrls: [
        'http://localhost:8080/',
        // Replace with your Amplify Hosting URL (keep the trailing slash):
        'https://master.YOUR_AMPLIFY_APP_ID.amplifyapp.com/',
      ],
      logoutUrls: [
        'http://localhost:8080/',
        'https://master.YOUR_AMPLIFY_APP_ID.amplifyapp.com/',
      ],
    },
  },
});
