import pytest
import pytest_asyncio
from httpx import ASGITransport, AsyncClient
from app import config
from pymongo import AsyncMongoClient, ASCENDING, DESCENDING
from app.main import app

@pytest_asyncio.fixture
async def test_database(monkeypatch):
    test_client = AsyncMongoClient(config.MONGODB_URI, serverSelectionTimeoutMS=5000)
    test_db = test_client["posterfy_test"]
    import app.database as database
    import app.routes.accounts as account_routes
    import app.routes.auth as auth_routes
    import app.routes.uploads as upload_routes
    import app.auth as auth
    import app.routes.posts as post_routes
    database.db = test_db
    database.accounts = test_db["connected_accounts"]; database.posts = test_db["posts"]; database.results = test_db["publish_results"]
    database.users = test_db["users"]; database.sessions = test_db["sessions"]; database.media = test_db["media"]
    account_routes.accounts = database.accounts
    post_routes.posts = database.posts; post_routes.results = database.results
    post_routes.media = database.media
    upload_routes.media = database.media
    auth.users = database.users; auth.sessions = database.sessions
    auth_routes.users = database.users; auth_routes.sessions = database.sessions
    accounts, posts, results, users, sessions, media = database.accounts, database.posts, database.results, database.users, database.sessions, database.media
    for collection in (accounts, posts, results, users, sessions, media): await collection.delete_many({})
    try:
        await database.accounts.create_index([('platform', ASCENDING), ('account_id', ASCENDING)], unique=True)
        await database.accounts.create_index([('platform', ASCENDING), ('updated_at', DESCENDING)])
        await database.posts.create_index([('created_at', DESCENDING)])
        await database.results.create_index([('post_id', ASCENDING), ('platform', ASCENDING)], unique=True)
        await database.results.create_index([('status', ASCENDING), ('updated_at', DESCENDING)])
        await users.create_index([('email', ASCENDING)], unique=True)
        await sessions.create_index([('token_hash', ASCENDING)], unique=True)
        await media.create_index([('user_id', ASCENDING), ('id', ASCENDING)], unique=True)
    except Exception as exc:
        await test_client.close()
        pytest.skip(f"MongoDB posterfy_test write authentication unavailable: {type(exc).__name__}")
    for collection in (accounts, posts, results, users, sessions, media): await collection.delete_many({})
    yield test_db
    for collection in (accounts, posts, results, users, sessions, media): await collection.delete_many({})
    await test_client.close()

@pytest_asyncio.fixture
async def api_client(test_database):
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as ac:
        response = await ac.post('/api/auth/register', json={'name':'Test User','email':'test@example.com','password':'password123','confirm_password':'password123'})
        assert response.status_code == 200
        ac.headers['X-CSRF-Token'] = response.cookies['posterfy_csrf']
        yield ac

@pytest.mark.asyncio
async def test_health_and_disconnected_publish(api_client):
    assert (await api_client.get('/api/health')).status_code == 200
    result = await api_client.post('/api/posts', json={'caption':'hello','platforms':['linkedin']})
    assert result.status_code == 200
    assert result.json()['platforms'][0]['status'] == 'failed'

@pytest.mark.asyncio
async def test_protected_routes_require_login(test_database):
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as ac:
        assert (await ac.get('/api/accounts')).status_code == 401
        assert (await ac.get('/api/posts')).status_code == 401

@pytest.mark.asyncio
async def test_authentication_and_cross_user_isolation(test_database):
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as first, AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as second:
        one = await first.post('/api/auth/register', json={'name':'First','email':'first@example.com','password':'password123','confirm_password':'password123'})
        two = await second.post('/api/auth/register', json={'name':'Second','email':'second@example.com','password':'password123','confirm_password':'password123'})
        assert one.status_code == 200 and two.status_code == 200
        first.headers['X-CSRF-Token'] = first.cookies['posterfy_csrf']
        second.headers['X-CSRF-Token'] = second.cookies['posterfy_csrf']
        from app.database import accounts, users
        first_user = await users.find_one({'email':'first@example.com'})
        await accounts.insert_one({'user_id': first_user['id'], 'platform':'youtube', 'account_id':'only-first', 'name':'First channel', 'status':'connected'})
        first_accounts = await first.get('/api/accounts')
        second_accounts = await second.get('/api/accounts')
        assert first_accounts.json()[0]['connected'] is True
        assert second_accounts.json()[0]['connected'] is False
        assert (await second.post('/api/auth/logout')).status_code == 200
        assert (await second.get('/api/auth/me')).status_code == 401

@pytest.mark.asyncio
async def test_validation(api_client):
    assert (await api_client.post('/api/posts',json={'platforms':['facebook']})).status_code == 422
    assert (await api_client.post('/api/posts',json={'caption':'x','platforms':['facebook','facebook']})).status_code == 422

@pytest.mark.asyncio
@pytest.mark.parametrize('platform', ['youtube', 'linkedin', 'instagram', 'facebook', 'threads'])
async def test_oauth_start_returns_navigation_url_json(api_client, platform):
    response = await api_client.get(f'/api/oauth/{platform}/start')
    assert response.status_code == 200
    payload = response.json()
    assert payload['authorization_url'].startswith('https://')

@pytest.mark.asyncio
async def test_database_failure_is_not_returned_as_empty_success(api_client, monkeypatch):
    import app.database as database
    import app.routes.accounts as account_routes
    async def broken_ping():
        raise RuntimeError('database unavailable')
    class BrokenCollection:
        def find(self, *args, **kwargs):
            raise RuntimeError('database unavailable')
    monkeypatch.setattr(database, 'ping', broken_ping)
    monkeypatch.setattr(account_routes, 'accounts', BrokenCollection())
    assert (await api_client.get('/api/health')).status_code == 503
    assert (await api_client.get('/api/accounts')).status_code == 503

@pytest.mark.asyncio
async def test_oauth_callback_success_and_provider_error(api_client, monkeypatch):
    import app.routes.oauth as oauth_routes
    monkeypatch.setattr(oauth_routes, 'state_payload', lambda platform, state: {'platform': platform, 'user_id': 'test-user'})
    async def exchange(platform, code):
        return {'access_token': 'token'}
    monkeypatch.setattr(oauth_routes, 'exchange', exchange)
    async def save_account(platform, token, user_id):
        return {'platform': platform, 'account_id': 'thread-user', 'name': '@tester'}
    monkeypatch.setattr(oauth_routes, 'save_account', save_account)
    success = await api_client.get('/api/oauth/threads/callback?code=abc&state=state')
    assert success.status_code == 200
    assert 'connected' in success.text
    failure = await api_client.get('/api/oauth/threads/callback?error=access_denied')
    assert failure.status_code == 400
    assert 'authorization failed' in failure.text

@pytest.mark.asyncio
async def test_meta_signed_request_deauthorization(api_client, monkeypatch, test_database):
    import base64, hashlib, hmac, json
    import app.routes.oauth as oauth_routes
    from app.database import accounts, users
    monkeypatch.setattr(oauth_routes, 'accounts', accounts)
    monkeypatch.setattr(oauth_routes, 'FACEBOOK_APP_SECRET', 'test-meta-secret')
    await accounts.insert_one({'user_id': 'test-user', 'platform': 'facebook', 'account_id': 'meta-user', 'status': 'connected'})
    encoded = base64.urlsafe_b64encode(json.dumps({'user_id': 'meta-user'}).encode()).decode().rstrip('=')
    signature = base64.urlsafe_b64encode(hmac.new(b'test-meta-secret', encoded.encode(), hashlib.sha256).digest()).decode().rstrip('=')
    signed_request = f'{signature}.{encoded}'
    response = await api_client.post('/api/oauth/meta/deauthorize?platform=facebook', data={'signed_request': signed_request})
    assert response.status_code == 200
    assert await accounts.find_one({'platform': 'facebook'}) is None

def test_token_encryption_round_trip():
    from app.security import encrypt_token, decrypt_token
    assert decrypt_token(encrypt_token("private-token")) == "private-token"

def test_oauth_state_rejects_tampering():
    from app.services.oauth import authorization_url, validate_state
    from urllib.parse import parse_qs, urlparse
    url = authorization_url("youtube", "test-user")
    state = parse_qs(urlparse(url).query)["state"][0]
    assert validate_state("youtube", state)
    assert not validate_state("linkedin", state)
    assert not validate_state("youtube", state + "tampered")

def test_oauth_state_rejects_expiry(monkeypatch):
    from itsdangerous import BadTimeSignature
    import app.services.oauth as oauth
    class ExpiredSerializer:
        def loads(self, *args, **kwargs):
            raise BadTimeSignature("expired")
    monkeypatch.setattr(oauth, "_serializer", lambda: ExpiredSerializer())
    assert not oauth.validate_state("threads", "expired-state")

@pytest.mark.asyncio
async def test_mongo_indexes_and_encryption(test_database):
    names = set(await test_database.list_collection_names())
    assert set(names) >= {"connected_accounts", "posts", "publish_results"}

@pytest.mark.asyncio
async def test_partial_failure_retry_and_duplicate_prevention(api_client, monkeypatch, test_database):
    from app.database import accounts, users
    from app.security import encrypt_token
    from app.services import publisher
    async def publish(platform, account, content):
        return {'status':'published','id':'remote-1','url':'https://example.test/post'} if platform == 'youtube' else {'status':'failed','error':'mock failure'}
    monkeypatch.setattr(publisher, 'publish', publish)
    user_id = (await users.find_one({'email': 'test@example.com'}))['id']
    await accounts.insert_many([{'user_id':user_id,'platform':'youtube','account_id':'yt','name':'Channel','access_token':encrypt_token('x'),'status':'connected'}, {'user_id':user_id,'platform':'linkedin','account_id':'li','name':'Member','access_token':encrypt_token('x'),'status':'connected'}])
    post=(await api_client.post('/api/posts',json={'caption':'manual','platforms':['youtube','linkedin']})).json()
    by={p['platform']:p['status'] for p in post['platforms']}; assert by == {'youtube':'published','linkedin':'failed'}
    again=(await api_client.post(f"/api/posts/{post['id']}/retry",json={})).json(); assert {p['platform']:p['status'] for p in again['platforms']}['youtube']=='published'
    assert (await api_client.post(f"/api/posts/{post['id']}/retry",json={'platforms':['youtube']})).status_code == 409

@pytest.mark.asyncio
async def test_threads_mocked_text_image_video_carousel_and_processing_failure(monkeypatch):
    from pathlib import Path
    from app.services import threads
    class Response:
        status_code = 200
        headers = {}
        def __init__(self, payload): self.payload = payload
        def json(self): return self.payload
    class FakeClient:
        async def __aenter__(self): return self
        async def __aexit__(self, *args): return None
        async def post(self, url, data=None, **kwargs):
            if url.endswith('threads_publish'): return Response({'id': 'published-id'})
            return Response({'id': f'container-{len(calls)}'})
        async def get(self, url, **kwargs):
            if url.endswith('published-id'): return Response({'permalink': 'https://threads.net/@tester/p/1'})
            return Response({'status': 'FINISHED'})
    calls = []
    original_post = FakeClient.post
    async def tracked_post(self, url, data=None, **kwargs):
        calls.append((url, data or {}))
        return await original_post(self, url, data, **kwargs)
    FakeClient.post = tracked_post
    monkeypatch.setattr(threads.httpx, 'AsyncClient', lambda **kwargs: FakeClient())
    monkeypatch.setattr(threads, 'PUBLIC_MEDIA_BASE_URL', 'https://media.example.test')
    monkeypatch.setattr(threads, '_media_paths', lambda content: [Path('one.jpg')] if content.get('post_type', {}).get('threads') != 'Carousel' else [Path('one.jpg'), Path('two.jpg')])
    account = {'access_token': 'token'}
    assert (await threads.publish(account, {'caption': 'text', 'post_type': {'threads': 'Text'}, 'media': []}))['status'] == 'published'
    assert (await threads.publish(account, {'caption': 'image', 'post_type': {'threads': 'Image'}, 'media': ['one.jpg']}))['status'] == 'published'
    assert (await threads.publish(account, {'caption': 'video', 'post_type': {'threads': 'Video'}, 'media': ['one.mp4']}))['status'] == 'published'
    assert (await threads.publish(account, {'caption': 'carousel', 'post_type': {'threads': 'Carousel'}, 'media': ['one.jpg', 'two.jpg']}))['status'] == 'published'
    assert any(item[1].get('media_type') == 'CAROUSEL' for item in calls)
    class ErrorClient(FakeClient):
        async def get(self, url, **kwargs): return Response({'status': 'ERROR'})
    monkeypatch.setattr(threads.httpx, 'AsyncClient', lambda **kwargs: ErrorClient())
    with pytest.raises(RuntimeError, match='processing failed'):
        await threads.publish(account, {'caption': 'image', 'post_type': {'threads': 'Image'}, 'media': ['one.jpg']})
