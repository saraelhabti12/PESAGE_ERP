import urllib.request
import urllib.parse
import json
import sys

def make_req(url, method="GET", headers=None, data=None):
    if headers is None:
        headers = {}
    req_data = None
    if data is not None:
        if isinstance(data, dict):
            if headers.get("Content-Type") == "application/x-www-form-urlencoded":
                req_data = urllib.parse.urlencode(data).encode("utf-8")
            else:
                headers["Content-Type"] = "application/json"
                req_data = json.dumps(data).encode("utf-8")
        elif isinstance(data, (bytes, bytearray)):
            req_data = data
            
    req = urllib.request.Request(url, data=req_data, headers=headers, method=method)
    try:
        with urllib.request.urlopen(req) as resp:
            content = resp.read().decode("utf-8")
            try:
                body = json.loads(content)
            except Exception:
                body = content
            return resp.status, body
    except urllib.error.HTTPError as e:
        err_content = e.read().decode("utf-8")
        try:
            body = json.loads(err_content)
        except Exception:
            body = err_content
        return e.code, body
    except Exception as e:
        return 0, str(e)

def test_endpoints():
    base_url = "http://localhost:8000/api/v1"
    
    # Login
    status, res = make_req(
        f"{base_url}/auth/login",
        method="POST",
        headers={"Content-Type": "application/json"},
        data={"email": "admin@example.com", "password": "CHANGE_THIS_PASSWORD"}
    )
    if status != 200:
        status, res = make_req(
            f"{base_url}/auth/login",
            method="POST",
            headers={"Content-Type": "application/json"},
            data={"email": "admin@pesage2000.ma", "password": "Admin@123456"}
        )
    if status != 200:
        status, res = make_req(
            f"{base_url}/auth/login",
            method="POST",
            headers={"Content-Type": "application/json"},
            data={"email": "admin@erp.local", "password": "AdminPassword123!"}
        )
    
    if status != 200:
        print(f"FAILED LOGIN: {status} {res}")
        sys.exit(1)
        
    token = res["access_token"]
    headers = {"Authorization": f"Bearer {token}"}
    print("Authentication successful.")

    print("\n--- 1. Testing GET /invoices ---")
    status, r1 = make_req(f"{base_url}/invoices", headers=headers)
    print("Status:", status)
    if status == 200:
        items = r1.get("items", []) if isinstance(r1, dict) else r1
        print(f"Retrieved {len(items)} invoices. Zero 500 errors!")
    else:
        print("Error:", str(r1)[:300])

    print("\n--- 2. Testing GET /expenses/stats ---")
    # without params
    s2, r2 = make_req(f"{base_url}/expenses/stats", headers=headers)
    print("Status (no params):", s2)
    if s2 == 200:
        print("Stats data:", json.dumps(r2, indent=2)[:300])
    else:
        print("Error:", str(r2)[:300])

    # with year
    s3, r3 = make_req(f"{base_url}/expenses/stats?year=2026", headers=headers)
    print("Status (year=2026):", s3)
    
    # with year and month
    s4, r4 = make_req(f"{base_url}/expenses/stats?year=2026&month=10", headers=headers)
    print("Status (year=2026&month=10):", s4)

    print("\n--- 3. Testing Recurring Expenses & Idempotence ---")
    s_rec_list, r_rec_list = make_req(f"{base_url}/expenses/recurring", headers=headers)
    print(f"Status GET /expenses/recurring: {s_rec_list}")
    
    # Check generate endpoint
    s_gen, r_gen = make_req(f"{base_url}/expenses/generate-recurring", method="POST", headers=headers)
    print(f"Status POST /expenses/generate-recurring: {s_gen}, body: {r_gen}")
    if s_gen == 200:
        s_gen2, r_gen2 = make_req(f"{base_url}/expenses/generate-recurring", method="POST", headers=headers)
        print(f"Status pass 2 (idempotence): {s_gen2}, body: {r_gen2}")

    print("\n--- 4. Testing Commercial Cycle References ---")
    # Check clients/customers
    s_cl, r_clients = make_req(f"{base_url}/customers", headers=headers)
    items_cl = r_clients if isinstance(r_clients, list) else r_clients.get("items", [])
    print(f"Customers status: {s_cl}, count: {len(items_cl)}")

    # Check suppliers
    s_sp, r_suppliers = make_req(f"{base_url}/suppliers", headers=headers)
    items_sp = r_suppliers if isinstance(r_suppliers, list) else r_suppliers.get("items", [])
    print(f"Suppliers status: {s_sp}, count: {len(items_sp)}")

    # Check products
    s_pr, r_products = make_req(f"{base_url}/products", headers=headers)
    items_pr = r_products if isinstance(r_products, list) else r_products.get("items", [])
    print(f"Products status: {s_pr}, count: {len(items_pr)}")

    # Check warehouses
    s_wh, r_warehouses = make_req(f"{base_url}/warehouses", headers=headers)
    items_wh = r_warehouses if isinstance(r_warehouses, list) else r_warehouses.get("items", [])
    print(f"Warehouses status: {s_wh}, count: {len(items_wh)}")

if __name__ == "__main__":
    test_endpoints()
