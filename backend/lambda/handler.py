"""Money Tracker API - AWS Lambda handler (API Gateway HTTP API, payload v2).

Every route is protected by the API Gateway Cognito JWT authorizer. The user id
is always taken from the verified token's ``sub`` claim, never from the request
body, so one signed-in user can only read or change their own items.

Routes:
    GET    /transactions?from=YYYY-MM-DD&to=YYYY-MM-DD
    POST   /transactions        body: {id, date, type, category, amount, note, created_at}
    DELETE /transactions/{id}
    GET    /assets
    POST   /assets              body: {id, kind, name, symbol, units, buy_price, current_price, note, created_at}
    DELETE /assets/{id}
"""

import base64
import json
import os
import re
import time
from decimal import Decimal, InvalidOperation

TX_TABLE = os.environ.get('TX_TABLE', 'MoneyTrackerTransactions')
ASSETS_TABLE = os.environ.get('ASSETS_TABLE', 'MoneyTrackerAssets')

MAX_MONEY = Decimal('9999999999.99')
MAX_UNITS = Decimal('1000000000')
DATE_RE = re.compile(r'^\d{4}-\d{2}-\d{2}$')
ID_RE = re.compile(r'^[A-Za-z0-9_-]{8,64}$')
ASSET_KINDS = ('stock', 'mutual_fund', 'asset')


class ApiError(Exception):
    def __init__(self, status, message):
        super().__init__(message)
        self.status = status
        self.message = message


def _table(name):
    """Return the DynamoDB table resource. Imported lazily so tests can stub it."""
    import boto3
    return boto3.resource('dynamodb').Table(name)


def _jsonable(value):
    if isinstance(value, Decimal):
        return int(value) if value == value.to_integral_value() else float(value)
    if isinstance(value, dict):
        return {k: _jsonable(v) for k, v in value.items()}
    if isinstance(value, list):
        return [_jsonable(v) for v in value]
    return value


def _resp(status, body=None):
    headers = {'Content-Type': 'application/json'}
    if body is None:
        return {'statusCode': status, 'headers': headers, 'body': ''}
    return {'statusCode': status, 'headers': headers, 'body': json.dumps(body, default=str)}


# --------------------------------------------------------------------------- #
# request helpers
# --------------------------------------------------------------------------- #

def _user_id(event):
    try:
        claims = event['requestContext']['authorizer']['jwt']['claims']
        sub = claims.get('sub')
    except (KeyError, TypeError):
        sub = None
    if not sub:
        raise ApiError(401, 'Unauthorized')
    return sub


def _route(event):
    ctx = event.get('requestContext') or {}
    method = (ctx.get('http') or {}).get('method') or event.get('httpMethod') or ''
    method = method.upper()
    path = event.get('rawPath') or event.get('path') or '/'
    for prefix in ('/transactions', '/assets'):
        idx = path.find(prefix)
        if idx >= 0:
            path = path[idx:]
            break
    path = path.rstrip('/') or '/'
    return method, path


def _body(event):
    raw = event.get('body') or ''
    if event.get('isBase64Encoded'):
        try:
            raw = base64.b64decode(raw).decode('utf-8')
        except Exception:
            raise ApiError(400, 'Invalid request body')
    if not raw:
        raise ApiError(400, 'Request body is required')
    try:
        data = json.loads(raw)
    except ValueError:
        raise ApiError(400, 'Invalid JSON body')
    if not isinstance(data, dict):
        raise ApiError(400, 'Body must be a JSON object')
    return data


def _valid_date(value):
    if not isinstance(value, str) or not DATE_RE.match(value):
        return False
    try:
        time.strptime(value, '%Y-%m-%d')
        return True
    except ValueError:
        return False


def _text(value, field, max_len, required=False):
    if value is None:
        value = ''
    if not isinstance(value, str):
        raise ApiError(400, field + ' must be text')
    value = value.strip()
    if required and not value:
        raise ApiError(400, field + ' is required')
    if len(value) > max_len:
        raise ApiError(400, field + ' is too long (max %d characters)' % max_len)
    return value


def _money(value, field, allow_zero=False):
    try:
        amount = Decimal(str(value))
    except (InvalidOperation, ValueError, TypeError):
        raise ApiError(400, field + ' must be a number')
    if not amount.is_finite():
        raise ApiError(400, field + ' must be a number')
    if amount < 0 or (amount == 0 and not allow_zero):
        raise ApiError(400, field + ' must be above 0')
    if amount > MAX_MONEY:
        raise ApiError(400, field + ' is too large')
    return amount.quantize(Decimal('0.01'))


def _units(value):
    try:
        units = Decimal(str(value))
    except (InvalidOperation, ValueError, TypeError):
        raise ApiError(400, 'units must be a number')
    if not units.is_finite() or units <= 0:
        raise ApiError(400, 'units must be above 0')
    if units > MAX_UNITS:
        raise ApiError(400, 'units are too large')
    return units


def _item_id(body):
    value = body.get('id')
    if not isinstance(value, str) or not ID_RE.match(value):
        raise ApiError(400, 'id is invalid')
    return value


def _created_at(value):
    if isinstance(value, str) and 0 < len(value) <= 40:
        return value
    return time.strftime('%Y-%m-%dT%H:%M:%S.000Z', time.gmtime())


def _is_conditional_failure(err):
    response = getattr(err, 'response', None) or {}
    return (response.get('Error') or {}).get('Code') == 'ConditionalCheckFailedException'


# --------------------------------------------------------------------------- #
# transactions
# --------------------------------------------------------------------------- #

def _list_transactions(event, user_id):
    params = event.get('queryStringParameters') or {}
    date_from = params.get('from')
    date_to = params.get('to')
    if not _valid_date(date_from) or not _valid_date(date_to):
        raise ApiError(400, 'from and to must be dates (YYYY-MM-DD)')
    if date_from > date_to:
        raise ApiError(400, 'from must not be after to')

    table = _table(TX_TABLE)
    items = []
    start_key = None
    while True:
        kwargs = {
            'KeyConditionExpression': 'userId = :u',
            'FilterExpression': '#d BETWEEN :from AND :to',
            'ExpressionAttributeNames': {'#d': 'date'},
            'ExpressionAttributeValues': {':u': user_id, ':from': date_from, ':to': date_to},
        }
        if start_key:
            kwargs['ExclusiveStartKey'] = start_key
        page = table.query(**kwargs)
        items.extend(page.get('Items', []))
        start_key = page.get('LastEvaluatedKey')
        if not start_key:
            break

    items.sort(key=lambda r: (r.get('date', ''), r.get('created_at', '')), reverse=True)
    return _resp(200, _jsonable(items))


def _create_transaction(event, user_id):
    body = _body(event)
    tx_id = _item_id(body)
    date = body.get('date')
    if not _valid_date(date):
        raise ApiError(400, 'date must be YYYY-MM-DD')
    tx_type = body.get('type')
    if tx_type not in ('income', 'expense'):
        raise ApiError(400, 'type must be income or expense')

    item = {
        'userId': user_id,
        'id': tx_id,
        'date': date,
        'type': tx_type,
        'category': _text(body.get('category'), 'category', 40, required=True),
        'amount': _money(body.get('amount'), 'amount'),
        'note': _text(body.get('note'), 'note', 200),
        'created_at': _created_at(body.get('created_at')),
    }
    try:
        _table(TX_TABLE).put_item(
            Item=item,
            ConditionExpression='attribute_not_exists(userId) AND attribute_not_exists(id)',
        )
    except Exception as err:
        if _is_conditional_failure(err):
            raise ApiError(409, 'An entry with this id already exists')
        raise
    return _resp(201, _jsonable(item))


# --------------------------------------------------------------------------- #
# assets
# --------------------------------------------------------------------------- #

def _list_assets(user_id):
    table = _table(ASSETS_TABLE)
    items = []
    start_key = None
    while True:
        kwargs = {
            'KeyConditionExpression': 'userId = :u',
            'ExpressionAttributeValues': {':u': user_id},
        }
        if start_key:
            kwargs['ExclusiveStartKey'] = start_key
        page = table.query(**kwargs)
        items.extend(page.get('Items', []))
        start_key = page.get('LastEvaluatedKey')
        if not start_key:
            break
    items.sort(key=lambda a: a.get('created_at', ''), reverse=True)
    return _resp(200, _jsonable(items))


def _create_asset(event, user_id):
    body = _body(event)
    asset_id = _item_id(body)
    kind = body.get('kind')
    if kind not in ASSET_KINDS:
        raise ApiError(400, 'kind must be one of: ' + ', '.join(ASSET_KINDS))

    item = {
        'userId': user_id,
        'id': asset_id,
        'kind': kind,
        'name': _text(body.get('name'), 'name', 60, required=True),
        'symbol': _text(body.get('symbol'), 'symbol', 20),
        'units': _units(body.get('units')),
        'buy_price': _money(body.get('buy_price'), 'buy_price', allow_zero=True),
        'current_price': _money(body.get('current_price'), 'current_price', allow_zero=True),
        'note': _text(body.get('note'), 'note', 200),
        'created_at': _created_at(body.get('created_at')),
    }
    try:
        _table(ASSETS_TABLE).put_item(
            Item=item,
            ConditionExpression='attribute_not_exists(userId) AND attribute_not_exists(id)',
        )
    except Exception as err:
        if _is_conditional_failure(err):
            raise ApiError(409, 'A holding with this id already exists')
        raise
    return _resp(201, _jsonable(item))


# --------------------------------------------------------------------------- #
# delete
# --------------------------------------------------------------------------- #

def _delete(table_name, user_id, item_id):
    if not ID_RE.match(item_id or ''):
        raise ApiError(400, 'id is invalid')
    _table(table_name).delete_item(Key={'userId': user_id, 'id': item_id})
    return _resp(204)


# --------------------------------------------------------------------------- #
# entry point
# --------------------------------------------------------------------------- #

def handler(event, context):
    try:
        method, path = _route(event)
        user_id = _user_id(event)

        if path == '/transactions':
            if method == 'GET':
                return _list_transactions(event, user_id)
            if method == 'POST':
                return _create_transaction(event, user_id)
            raise ApiError(405, 'Method not allowed')

        if path.startswith('/transactions/'):
            if method == 'DELETE':
                return _delete(TX_TABLE, user_id, path.split('/', 2)[2])
            raise ApiError(405, 'Method not allowed')

        if path == '/assets':
            if method == 'GET':
                return _list_assets(user_id)
            if method == 'POST':
                return _create_asset(event, user_id)
            raise ApiError(405, 'Method not allowed')

        if path.startswith('/assets/'):
            if method == 'DELETE':
                return _delete(ASSETS_TABLE, user_id, path.split('/', 2)[2])
            raise ApiError(405, 'Method not allowed')

        raise ApiError(404, 'Not found')

    except ApiError as err:
        return _resp(err.status, {'error': err.message})
    except Exception as err:  # do not leak internals to the browser
        print('Unhandled error:', repr(err))
        return _resp(500, {'error': 'Server error'})
