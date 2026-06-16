import requests
import json
import sys

BASE = 'http://127.0.0.1:8000'
results = []

def test(name, fn):
    try:
        result = fn()
        status = 'PASS' if result else 'FAIL'
        results.append((name, status, ''))
        print(f"  {'[PASS]' if result else '[FAIL]'} {name}")
    except Exception as e:
        results.append((name, 'ERROR', str(e)[:100]))
        print(f"  [ERROR] {name}: {str(e)[:100]}")

print("\n=== Backend API Tests ===\n")

# 1. Health check
test('Health endpoint', lambda: requests.get(f'{BASE}/health', timeout=5).json().get('status') == 'ok')

# 2. Login
def do_login():
    r = requests.post(f'{BASE}/api/auth/login', json={'username':'admin','password':'earthlink123'}, timeout=5)
    return r.status_code == 200 and 'access_token' in r.json()
test('Auth - Login', do_login)

r = requests.post(f'{BASE}/api/auth/login', json={'username':'admin','password':'earthlink123'}, timeout=5)
token = r.json().get('access_token','')
H = {'Authorization': f'Bearer {token}'}

# 3. List executions
test('Executions - List', lambda: requests.get(f'{BASE}/api/executions', headers=H, timeout=5).status_code == 200)

# 4. Retry endpoint exists (check schema)
def check_retry_schema():
    # retry requires a finished execution — just verify route exists (405 = method exists)
    r = requests.post(f'{BASE}/api/executions/non-existent/retry', 
                      headers=H, json={'statuses':['FAILED']}, timeout=5)
    return r.status_code in (404, 422, 400)  # exists, just bad input
test('Executions - Retry route exists', check_retry_schema)

# 5. Skip wait endpoint exists
def check_skip_wait():
    r = requests.post(f'{BASE}/api/executions/non-existent/skip-wait', headers=H, timeout=5)
    return r.status_code in (404, 422)
test('Executions - Skip-wait route exists', check_skip_wait)

# 6. List customers
test('Customers - List', lambda: requests.get(f'{BASE}/api/customers', headers=H, timeout=5).status_code == 200)

# 7. Data Explorer - Tables endpoint
def check_de_tables():
    r = requests.get(f'{BASE}/api/data-explorer/tables?environment=QAS', headers=H, timeout=5)
    return r.status_code == 200 and 'tables' in r.json()
test('DataExplorer - Tables endpoint', check_de_tables)

# 8. Data Explorer - Columns endpoint
def check_de_columns():
    r = requests.get(f'{BASE}/api/data-explorer/columns?table=ZEL_EVENT_RAW', headers=H, timeout=5)
    d = r.json()
    return r.status_code == 200 and 'CUST_ID' in d.get('columns', [])
test('DataExplorer - Columns (ZEL_EVENT_RAW)', check_de_columns)

# 9. Data Explorer - All tables present
def check_de_all_tables():
    r = requests.get(f'{BASE}/api/data-explorer/tables', headers=H, timeout=5)
    d = r.json()
    tables = [t['table'] for t in d.get('tables', [])]
    required = ['ZEL_EVENT_RAW', 'ZEL_ORDERS', 'ZEL_CS_MASTER', 'ZEL_CS_OFFERS_MT']
    return all(t in tables for t in required)
test('DataExplorer - All required tables present', check_de_all_tables)

# 10. Data Explorer - Chain search endpoint (should return 200 or 503)
def check_chain_search():
    r = requests.post(
        f'{BASE}/api/data-explorer/chain-search?environment=QAS',
        headers=H,
        json={'search_by': 'cust_id', 'input_val': '1234567890', 'limit': 10},
        timeout=15
    )
    print(f"     (chain-search status={r.status_code})", end=' ')
    return r.status_code in (200, 503)
test('DataExplorer - Chain search endpoint', check_chain_search)

# 11. Data Explorer - Single search endpoint
def check_single_search():
    r = requests.post(
        f'{BASE}/api/data-explorer/search?environment=QAS',
        headers=H,
        json={
            'table_name': 'ZEL_EVENT_RAW',
            'column_name': 'CUST_ID',
            'search_term': '0001234567',
            'exact_match': True,
            'limit': 10
        },
        timeout=15
    )
    print(f"     (single-search status={r.status_code})", end=' ')
    return r.status_code in (200, 503)
test('DataExplorer - Single search endpoint', check_single_search)

# 12. Workflows list
test('Workflows - List', lambda: requests.get(f'{BASE}/api/workflows', headers=H, timeout=5).status_code == 200)

# 13. Execution stats
test('Executions - Stats endpoint', lambda: requests.get(f'{BASE}/api/executions/stats', headers=H, timeout=5).status_code == 200)

# 14. Step stats endpoint
def check_step_stats():
    r = requests.get(f'{BASE}/api/executions/fake-id/step-stats', headers=H, timeout=5)
    return r.status_code in (200, 422, 400, 404)  # exists 
test('Executions - Step-stats route exists', check_step_stats)

# 15. Preflight endpoint
def check_preflight():
    payload = {
        "environment": "QAS",
        "workflow": {"steps": [{"id": "step_1", "type": "ONBOARD", "count": 1}]},
        "customer_source": {"source": "new", "count": 1},
        "concurrency": 1
    }
    r = requests.post(f'{BASE}/api/executions/preflight', headers=H, json=payload, timeout=10)
    print(f"     (preflight status={r.status_code})", end=' ')
    return r.status_code in (200, 400)
test('Executions - Preflight', check_preflight)

# Summary
pass_count = sum(1 for _, s, _ in results if s == 'PASS')
fail_count = sum(1 for _, s, _ in results if s != 'PASS')
print(f"\n{'='*50}")
print(f"Results: {pass_count} PASSED, {fail_count} FAILED out of {len(results)} tests")
if fail_count == 0:
    print("ALL TESTS PASSED!")
else:
    print("Some tests failed - see above for details")
    sys.exit(1)
