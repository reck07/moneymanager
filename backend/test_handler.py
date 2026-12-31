"""Local unit tests for lambda/handler.py using an in-memory fake DynamoDB.

Run from the repository root:  python backend/test_handler.py
No AWS account, credentials or boto3 needed.
"""

import json
import os
import sys
import unittest
from decimal import Decimal

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, 'lambda'))
import handler  # noqa: E402


class FakeTable:
    def __init__(self):
        self.items = {}

    def put_item(self, Item, ConditionExpression=None):
        key = (Item['userId'], Item['id'])
        if ConditionExpression and key in self.items:
            err = RuntimeError('condition failed')
            err.response = {'Error': {'Code': 'ConditionalCheckFailedException'}}
            raise err
        self.items[key] = dict(Item)

    def query(self, ExpressionAttributeValues, FilterExpression=None, **kwargs):
        result = []
        for (user_id, _), item in self.items.items():
            if user_id != ExpressionAttributeValues[':u']:
                continue
            if FilterExpression:
                if not (ExpressionAttributeValues[':from'] <= item.get('date', '') <= ExpressionAttributeValues[':to']):
                    continue
            result.append(dict(item))
        return {'Items': result}

    def delete_item(self, Key):
        self.items.pop((Key['userId'], Key['id']), None)


class FakeDynamo:
    def __init__(self):
        self.tables = {}

    def table(self, name):
        return self.tables.setdefault(name, FakeTable())


def event(method, path, *, sub='user-1', body=None, query=None):
    ev = {
        'rawPath': path,
        'requestContext': {'http': {'method': method}},
    }
    if sub is not None:
        ev['requestContext']['authorizer'] = {'jwt': {'claims': {'sub': sub, 'email': sub + '@example.com'}}}
    if body is not None:
        ev['body'] = json.dumps(body)
    if query is not None:
        ev['queryStringParameters'] = query
    return ev


def body_of(resp):
    return json.loads(resp['body']) if resp.get('body') else None


class HandlerTests(unittest.TestCase):
    def setUp(self):
        self.dynamo = FakeDynamo()
        self._orig_table = handler._table
        handler._table = lambda name: self.dynamo.table(name)

    def tearDown(self):
        handler._table = self._orig_table

    # ---------------- transactions ----------------

    def test_missing_token_is_401(self):
        resp = handler.handler(event('GET', '/transactions', sub=None, query={'from': '2026-01-01', 'to': '2026-01-31'}), None)
        self.assertEqual(resp['statusCode'], 401)

    def test_add_list_filter_and_delete_transaction(self):
        tx = {'id': 'tx-00000001', 'date': '2026-01-15', 'type': 'expense', 'category': 'Food',
              'amount': 123.45, 'note': 'lunch', 'created_at': '2026-01-15T10:00:00.000Z'}
        resp = handler.handler(event('POST', '/transactions', body=tx), None)
        self.assertEqual(resp['statusCode'], 201, resp['body'])
        self.assertEqual(body_of(resp)['amount'], 123.45)

        handler.handler(event('POST', '/transactions', body={**tx, 'id': 'tx-00000002', 'date': '2026-02-02'}), None)

        resp = handler.handler(event('GET', '/transactions', query={'from': '2026-01-01', 'to': '2026-01-31'}), None)
        self.assertEqual(resp['statusCode'], 200)
        items = body_of(resp)
        self.assertEqual([i['id'] for i in items], ['tx-00000001'])

        resp = handler.handler(event('DELETE', '/transactions/tx-00000001'), None)
        self.assertEqual(resp['statusCode'], 204)
        resp = handler.handler(event('GET', '/transactions', query={'from': '2026-01-01', 'to': '2026-01-31'}), None)
        self.assertEqual(body_of(resp), [])

    def test_users_are_isolated(self):
        tx = {'id': 'tx-00000001', 'date': '2026-01-15', 'type': 'income', 'category': 'Salary',
              'amount': 5000, 'note': ''}
        handler.handler(event('POST', '/transactions', sub='alice', body=tx), None)
        resp = handler.handler(event('GET', '/transactions', sub='bob', query={'from': '2026-01-01', 'to': '2026-01-31'}), None)
        self.assertEqual(body_of(resp), [])
        # bob cannot delete alice's row
        handler.handler(event('DELETE', '/transactions/tx-00000001', sub='bob'), None)
        resp = handler.handler(event('GET', '/transactions', sub='alice', query={'from': '2026-01-01', 'to': '2026-01-31'}), None)
        self.assertEqual(len(body_of(resp)), 1)

    def test_validation_errors(self):
        base = {'id': 'tx-00000001', 'date': '2026-01-15', 'type': 'expense', 'category': 'Food',
                'amount': 10, 'note': ''}
        bad_cases = [
            {**base, 'amount': 0},
            {**base, 'amount': -5},
            {**base, 'amount': 'abc'},
            {**base, 'date': '2026-13-40'},
            {**base, 'type': 'refund'},
            {**base, 'category': ''},
            {**base, 'category': 'x' * 41},
            {**base, 'note': 'n' * 201},
            {**base, 'id': 'bad id!'},
        ]
        for case in bad_cases:
            resp = handler.handler(event('POST', '/transactions', body=case), None)
            self.assertEqual(resp['statusCode'], 400, (case, resp['body']))

    def test_duplicate_id_is_409(self):
        tx = {'id': 'tx-00000001', 'date': '2026-01-15', 'type': 'expense', 'category': 'Food', 'amount': 10, 'note': ''}
        self.assertEqual(handler.handler(event('POST', '/transactions', body=tx), None)['statusCode'], 201)
        self.assertEqual(handler.handler(event('POST', '/transactions', body=tx), None)['statusCode'], 409)

    def test_bad_range_is_400(self):
        resp = handler.handler(event('GET', '/transactions', query={'from': '2026-02-01', 'to': '2026-01-01'}), None)
        self.assertEqual(resp['statusCode'], 400)
        resp = handler.handler(event('GET', '/transactions', query={'from': 'nope', 'to': '2026-01-01'}), None)
        self.assertEqual(resp['statusCode'], 400)

    # ---------------- assets ----------------

    def test_asset_create_list_delete(self):
        asset = {'id': 'as-00000001', 'kind': 'stock', 'name': 'Example Ltd', 'symbol': 'EX',
                 'units': 10.5, 'buy_price': 100, 'current_price': 120.25, 'note': 'long term'}
        resp = handler.handler(event('POST', '/assets', body=asset), None)
        self.assertEqual(resp['statusCode'], 201, resp['body'])
        saved = body_of(resp)
        self.assertEqual(saved['units'], 10.5)
        self.assertEqual(saved['current_price'], 120.25)

        resp = handler.handler(event('GET', '/assets'), None)
        self.assertEqual(resp['statusCode'], 200)
        self.assertEqual(len(body_of(resp)), 1)

        self.assertEqual(handler.handler(event('DELETE', '/assets/as-00000001'), None)['statusCode'], 204)
        self.assertEqual(body_of(handler.handler(event('GET', '/assets'), None)), [])

    def test_asset_validation(self):
        base = {'id': 'as-00000001', 'kind': 'stock', 'name': 'X', 'symbol': '', 'units': 1,
                'buy_price': 10, 'current_price': 10, 'note': ''}
        for case in [
            {**base, 'kind': 'gold'},
            {**base, 'name': ''},
            {**base, 'name': 'n' * 61},
            {**base, 'symbol': 's' * 21},
            {**base, 'units': 0},
            {**base, 'buy_price': -1},
            {**base, 'current_price': 'abc'},
        ]:
            resp = handler.handler(event('POST', '/assets', body=case), None)
            self.assertEqual(resp['statusCode'], 400, (case, resp['body']))

    def test_unknown_route_and_method(self):
        self.assertEqual(handler.handler(event('GET', '/nope'), None)['statusCode'], 404)
        self.assertEqual(handler.handler(event('PATCH', '/transactions'), None)['statusCode'], 405)
        self.assertEqual(handler.handler(event('GET', '/transactions/tx-00000001'), None)['statusCode'], 405)


if __name__ == '__main__':
    unittest.main(verbosity=2)
