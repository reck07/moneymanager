import { defineBackend } from '@aws-amplify/backend';
import { auth } from './auth/resource';
import { data } from './data/resource';

/**
 * Money Tracker backend:
 *   - Auth: Amazon Cognito (email + password, Google federation, email
 *     verification, forgotten password) defined in amplify/auth/resource.ts
 *   - Data: AWS AppSync + Amazon DynamoDB (owner-only access) defined in
 *     amplify/data/resource.ts
 *
 * Deploy with `npx ampx sandbox` (development) or connect this repository to
 * AWS Amplify Hosting, which runs `npx ampx pipeline-deploy` and writes
 * `amplify_outputs.json` for the front end.
 */
defineBackend({
  auth,
  data,
});
