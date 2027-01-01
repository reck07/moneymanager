// Static checks for the AWS Amplify backend + frontend wiring.
// Run with: npm test   (no AWS account or network needed)
import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync, existsSync } from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';

const root = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..');
const read = (rel) => readFileSync(path.join(root, rel), 'utf8');

const authTs = read('amplify/auth/resource.ts');
const dataTs = read('amplify/data/resource.ts');
const backendTs = read('amplify/backend.ts');
const bridge = read('src/aws-bridge.js');
const html = read('index.html');
const buildSpec = read('amplify.yml');
const pkg = JSON.parse(read('package.json'));

test('Amplify backend wires auth + data', () => {
  assert.match(backendTs, /defineBackend\(\{[\s\S]*auth[\s\S]*data[\s\S]*\}\)/);
  assert.match(authTs, /defineAuth\(/);
  assert.match(dataTs, /defineData\(/);
});

test('Cognito: email/password, email verification code and Google provider', () => {
  assert.match(authTs, /loginWith:\s*\{/);
  assert.match(authTs, /email:\s*\{/);
  assert.match(authTs, /verificationEmailStyle:\s*'CODE'/);
  assert.match(authTs, /externalProviders:\s*\{/);
  assert.match(authTs, /google:\s*\{/);
  assert.match(authTs, /clientId:\s*secret\('GOOGLE_CLIENT_ID'\)/);
  assert.match(authTs, /clientSecret:\s*secret\('GOOGLE_CLIENT_SECRET'\)/);
  assert.match(authTs, /callbackUrls:/);
  assert.match(authTs, /logoutUrls:/);
  // No literal Google OAuth secrets committed.
  assert.doesNotMatch(authTs, /GOCSPX-|apps\.googleusercontent\.com/);
});

test('AppSync/DynamoDB: Transaction + Asset models exist', () => {
  for (const field of ['date', 'type', 'category', 'amount', 'note', 'created_at']) {
    assert.match(dataTs, new RegExp(`\\b${field}:\\s*a\\.`), `Transaction.${field}`);
  }
  for (const field of ['kind', 'name', 'symbol', 'units', 'buy_price', 'current_price', 'note', 'created_at']) {
    assert.match(dataTs, new RegExp(`\\b${field}:\\s*a\\.`), `Asset.${field}`);
  }
  assert.match(dataTs, /Transaction:\s*a/);
  assert.match(dataTs, /Asset:\s*a/);
});

test('Data authorisation: owner-only access, no public API key', () => {
  const owners = dataTs.match(/allow\.owner\(\)/g) || [];
  assert.equal(owners.length, 2, 'both models must use allow.owner()');
  assert.match(dataTs, /defaultAuthorizationMode:\s*'userPool'/);
  assert.doesNotMatch(dataTs, /allow\.publicApiKey\(\)|apiKey/i);
  // No broad rule that would let any signed-in user see all rows, and no
  // schema-level authorization that could override the per-model owner rules.
  assert.doesNotMatch(dataTs, /allow\.authenticated\(\)/);
  const authBlocks = dataTs.match(/\.authorization\(/g) || [];
  assert.equal(authBlocks.length, 2, 'authorization must be declared on the two models only');
});

test('Browser bridge uses Amplify Auth + Data only (no custom REST, no token storage)', () => {
  assert.match(bridge, /from 'aws-amplify\/auth'/);
  assert.match(bridge, /from 'aws-amplify\/data'/);
  assert.match(bridge, /aws-amplify\/auth\/enable-oauth-listener/);
  assert.match(bridge, /signInWithRedirect\(\{ provider: 'Google' \}\)/);
  assert.match(bridge, /generateClient\(\)/);
  assert.match(bridge, /client\.models/);
  const fns = ['signIn', 'signUp', 'confirmSignUp', 'resendSignUpCode', 'resetPassword', 'confirmResetPassword', 'signOut', 'fetchAuthSession', 'getCurrentUser'];
  for (const fn of fns) assert.match(bridge, new RegExp(`\\b${fn}\\b`), fn);
  for (const model of ['Transaction', 'Asset']) {
    assert.match(bridge, new RegExp(`models\\(\\)\\.${model}`), model);
  }
  assert.match(bridge, /window\.AWSBridge = \{/);
  // The frontend must never persist raw tokens itself.
  assert.doesNotMatch(bridge, /localStorage\.setItem/);
  assert.doesNotMatch(html, /localStorage\.setItem\([^)]*token/i);
  assert.doesNotMatch(bridge, /aws_secret_access_key|AKIA[0-9A-Z]{16}/);
});

test('index.html keeps the app UI and connects through AWSBridge', () => {
  assert.match(html, /<script src="\.\/aws-bridge\.js"><\/script>/);
  assert.match(html, /id="gateGoogle"/);
  assert.match(html, /Continue with Google/);
  for (const fn of ['signInWithGoogle', 'createTransaction', 'updateTransaction', 'deleteTransaction', 'listTransactions', 'listAssets', 'createAsset', 'deleteAsset']) {
    assert.match(html, new RegExp(`\\b${fn}\\b`), fn);
  }
  assert.match(html, /data-edit="/);
  assert.match(html, /id="cancelEdit"/);
  assert.match(html, /Edit transaction/);
  assert.match(html, /Save changes/);
  // Old Supabase and REST/SAM setup are gone from the front end.
  assert.doesNotMatch(html, /supabase/i);
  assert.doesNotMatch(html, /apiFetch|cognitoCall|InitiateAuth|execute-api|BUILT_IN/);
  assert.doesNotMatch(html, /AKIA[0-9A-Z]{16}/);
});

test('Old SAM/API Gateway backend folder is removed', () => {
  assert.equal(existsSync(path.join(root, 'backend', 'template.yaml')), false);
  assert.equal(existsSync(path.join(root, 'backend', 'lambda', 'handler.py')), false);
});

test('Amplify Hosting build spec deploys backend then frontend', () => {
  assert.match(buildSpec, /npx ampx pipeline-deploy --branch \$AWS_BRANCH --app-id \$AWS_APP_ID/);
  assert.match(buildSpec, /npm ci/);
  assert.match(buildSpec, /npm run build/);
  assert.match(buildSpec, /baseDirectory:\s*dist/);
  assert.equal(pkg.scripts.build, 'node scripts/build.mjs');
  assert.ok(pkg.scripts.sandbox);
  assert.ok(pkg.scripts.test);
});

test('Service worker is bumped and never caches amplify_outputs.json', () => {
  const sw = read('sw.js');
  assert.match(sw, /const CACHE = 'money-tracker-v12'/);
  assert.match(sw, /'\.\/aws-bridge\.js'/);
  assert.match(sw, /url\.pathname\.endsWith\('\/amplify_outputs\.json'\)\) return;/);
});

test('Generated backend config is not committed', () => {
  assert.match(read('.gitignore'), /^amplify_outputs\.json$/m);
});
