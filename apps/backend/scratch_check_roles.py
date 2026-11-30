import urllib.request
import json

login_req = urllib.request.Request(
    'http://localhost:8001/api/v1/auth/login',
    data=json.dumps({'email': 'admin@example.com', 'password': 'CHANGE_THIS_PASSWORD'}).encode('utf-8'),
    headers={'Content-Type': 'application/json'},
    method='POST'
)
with urllib.request.urlopen(login_req) as resp:
    token = json.loads(resp.read().decode('utf-8'))['access_token']

req = urllib.request.Request(
    'http://localhost:8001/api/v1/roles',
    headers={'Authorization': f'Bearer {token}'},
    method='GET'
)
with urllib.request.urlopen(req) as resp:
    roles = json.loads(resp.read().decode('utf-8'))
    for r in roles:
        p_codes = [p['code'] for p in r.get('permissions', [])]
        print(f"Role: {r['name']}, perms count: {len(p_codes)}")
        cust_perms = [p for p in p_codes if 'customer' in p or 'partner' in p or 'interv' in p or 'maint' in p]
        print(f"   Relevant perms: {cust_perms}")
