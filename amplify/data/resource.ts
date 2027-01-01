import { a, defineData, type ClientSchema } from '@aws-amplify/backend';

/**
 * AppSync GraphQL schema backed by DynamoDB.
 *
 * Both models use owner-based authorization: AppSync records the Cognito
 * user's `sub` as `owner` on every created item and only lets that same
 * signed-in user read, update or delete it. The client never sends an owner
 * or user id — the identity comes from the verified Cognito JWT.
 */
const schema = a
  .schema({
    Transaction: a
      .model({
        id: a.id().required(),
        date: a.string().required(),
        type: a.string().required(),
        category: a.string().required(),
        amount: a.float().required(),
        note: a.string(),
        created_at: a.string(),
      })
      .authorization((allow) => [allow.owner()]),

    Asset: a
      .model({
        id: a.id().required(),
        kind: a.string().required(),
        name: a.string().required(),
        symbol: a.string(),
        units: a.float().required(),
        buy_price: a.float().required(),
        current_price: a.float().required(),
        note: a.string(),
        created_at: a.string(),
      })
      .authorization((allow) => [allow.owner()]),
  });

export type Schema = ClientSchema<typeof schema>;

export const data = defineData({
  schema,
  name: 'MoneyTrackerData',
  authorizationModes: {
    // All requests must come from signed-in Cognito users (no API key).
    defaultAuthorizationMode: 'userPool',
  },
});
