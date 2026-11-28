"""
End-to-end API test against a running server (no extra dependencies).

    BASE_URL=http://localhost:8030/api \
    ADMIN_PHONE=+254700000001 ADMIN_PASSWORD='Admin@1234' \
    uv run python tests/test_e2e_api.py

Creates fresh users each run, so it is safe to run repeatedly. Admin-only checks
are skipped when ADMIN_PHONE / ADMIN_PASSWORD are not set.
"""
import json
import os
import random
import sys
import urllib.error
import urllib.request
import uuid

BASE = os.environ.get("BASE_URL", "http://localhost:8030/api").rstrip("/")
ADMIN_PHONE = os.environ.get("ADMIN_PHONE")
ADMIN_PASSWORD = os.environ.get("ADMIN_PASSWORD")
INTERNAL_KEY = os.environ.get("INTERNAL_API_KEY")

passed = 0


def call(method, path, body=None, token=None, headers=None):
    h = {"Content-Type": "application/json", **(headers or {})}
    if token:
        h["Authorization"] = f"Bearer {token}"
    data = json.dumps(body).encode() if body is not None else None
    req = urllib.request.Request(BASE + path, data=data, headers=h, method=method)
    try:
        with urllib.request.urlopen(req) as r:
            raw = r.read().decode()
            return r.status, (json.loads(raw) if raw else None)
    except urllib.error.HTTPError as e:
        raw = e.read().decode()
        try:
            return e.code, json.loads(raw)
        except ValueError:
            return e.code, raw


def check(cond, label, detail=None):
    global passed
    if not cond:
        print(f"  FAIL  {label}\n        {detail!r}")
        sys.exit(1)
    passed += 1
    print(f"  ok    {label}")


def phone():
    return "+2547" + "".join(random.choice("0123456789") for _ in range(8))


def register(role, name, **extra):
    p = phone()
    s, d = call("POST", "/auth/register", {
        "fullName": name, "businessName": f"{name} Ltd", "phoneNumber": p, "role": role,
        "county": "Nairobi", "password": "Secure123!", **extra,
    })
    check(s == 201 and d["data"]["accessToken"] and d["data"]["user"]["role"] == role, f"register {role}", d)
    return p, d["data"]["accessToken"], d["data"]["refreshToken"], d["data"]["user"]


def main():
    print(f"Testing {BASE}")

    # ---------------- Auth ----------------
    print("\n[auth]")
    m_phone, m_tok, m_refresh, m_user = register("MANUFACTURER", "Test Maker", businessType="METAL_FABRICATION")
    s, d = call("POST", "/auth/register", {"fullName": "Dup", "phoneNumber": m_phone, "role": "MANUFACTURER", "password": "Secure123!"})
    check(s == 409 and d["error"]["code"] == "PHONE_ALREADY_REGISTERED", "duplicate phone → 409", d)
    s, d = call("POST", "/auth/register", {"fullName": "X", "phoneNumber": "12345", "role": "MANUFACTURER", "password": "short"})
    check(s == 400 and d["error"]["code"] == "VALIDATION_ERROR" and "phoneNumber" in d["error"]["fields"], "invalid input → 400 with fields", d)
    s, d = call("POST", "/auth/register", {"fullName": "Sneaky", "phoneNumber": phone(), "role": "ADMIN", "password": "Secure123!"})
    check(s == 400, "cannot self-register as ADMIN", d)

    local = "0" + m_phone[4:]
    s, d = call("POST", "/auth/login", {"phoneNumber": local, "password": "Secure123!"})
    check(s == 200 and d["data"]["expiresIn"] == 3600, "login with 07xx format", d)
    s, d = call("POST", "/auth/login", {"phoneNumber": m_phone, "password": "wrong-password"})
    check(s == 401 and d["error"]["code"] == "INVALID_CREDENTIALS", "wrong password → 401", d)

    s, d = call("POST", "/auth/refresh", {"refreshToken": m_refresh})
    check(s == 200 and d["data"]["accessToken"], "refresh → new access token", d)
    s, d = call("POST", "/auth/refresh", {"refreshToken": "garbage"})
    check(s == 401 and d["error"]["code"] == "INVALID_REFRESH_TOKEN", "bad refresh → 401", d)

    s, d = call("GET", "/users/me", token=m_tok)
    check(s == 200 and d["data"]["profile"]["businessType"] == "METAL_FABRICATION", "GET /users/me with ManufacturerProfile", d)
    s, d = call("PUT", "/users/me", {"county": "Kiambu", "businessName": "Renamed Works"}, token=m_tok)
    check(s == 200 and d["data"]["user"]["county"] == "Kiambu", "PUT /users/me", d)
    s, _ = call("GET", "/users/me")
    check(s == 401, "no token → 401")

    # lockout on a throwaway account
    lock_phone, *_ = register("MANUFACTURER", "Lock Test")
    codes = [call("POST", "/auth/login", {"phoneNumber": lock_phone, "password": "nope-nope"})[0] for _ in range(5)]
    check(codes[-1] == 423, "5 bad logins → 423 ACCOUNT_LOCKED", codes)

    # forgot / reset password
    s, d = call("POST", "/auth/forgot-password", {"phoneNumber": m_phone})
    otp = (d.get("meta") or {}).get("devOtp")
    check(s == 200, "forgot-password → 200", d)
    if otp:
        wrong = "000000" if otp != "000000" else "111111"
        s, d = call("POST", "/auth/reset-password", {"phoneNumber": m_phone, "otp": wrong, "newPassword": "NewSecure123"})
        check(s == 400 and d["error"]["code"] == "INVALID_OTP", "wrong OTP → 400 INVALID_OTP", d)
        s, d = call("POST", "/auth/reset-password", {"phoneNumber": m_phone, "otp": otp, "newPassword": "NewSecure123"})
        check(s == 200, "reset-password with OTP", d)
        s, d = call("POST", "/auth/login", {"phoneNumber": m_phone, "password": "NewSecure123"})
        check(s == 200, "login with new password", d)
        m_tok = d["data"]["accessToken"]
    else:
        print("  skip  OTP reset (devOtp not exposed — ENVIRONMENT is not development)")

    # ---------------- Catalog ----------------
    print("\n[catalog]")
    s_phone, s_tok, _, s_user = register("SUPPLIER", "Test Supplier")
    item_body = {
        "name": f"Test steel sheet {uuid.uuid4().hex[:5]}", "category": "METAL", "unit": "SHEET",
        "retailPricePerUnit": 1000, "bulkPricePerUnit": 800, "bulkThresholdQuantity": 50, "stockQuantity": 400,
    }
    s, d = call("POST", "/catalog", item_body, token=m_tok)
    check(s == 403 and d["error"]["code"] == "FORBIDDEN", "manufacturer cannot create catalog item", d)
    s, d = call("POST", "/catalog", {**item_body, "bulkPricePerUnit": 2000}, token=s_tok)
    check(s == 400, "bulk price above retail rejected", d)
    s, d = call("POST", "/catalog", item_body, token=s_tok)
    check(s == 201 and d["data"]["bulkThresholdQuantity"] == 50, "supplier creates catalog item", d)
    item = d["data"]
    s, d = call("GET", f"/catalog?search={item['name'].split()[-1]}")
    check(s == 200 and any(i["id"] == item["id"] for i in d["data"]) and d["meta"]["totalItems"] >= 1, "public search + pagination meta", d)
    s, d = call("GET", f"/catalog/supplier/{s_user['id']}")
    check(s == 200 and len(d["data"]) == 1, "supplier catalog", d)
    s, d = call("PUT", f"/catalog/{item['id']}", {"stockQuantity": 350}, token=s_tok)
    check(s == 200 and d["data"]["stockQuantity"] == 350, "owner updates item", d)
    _, other_tok, _, _ = register("SUPPLIER", "Other Supplier")
    s, d = call("PUT", f"/catalog/{item['id']}", {"stockQuantity": 1}, token=other_tok)
    check(s == 403, "non-owner cannot update", d)
    s, d = call("GET", "/users/me", token=s_tok)
    check(d["data"]["profile"]["catalogItemCount"] == 1, "SupplierProfile.catalogItemCount", d)

    # ---------------- RFQ + pools ----------------
    print("\n[rfq + pools]")
    s, d = call("POST", "/rfq/parse", {"rawText": f"I need 10 {item['name'].lower()}", "inputChannel": "APP_TEXT"}, token=m_tok)
    check(s == 200 and d["data"]["parsed"]["matchedCatalogItemId"] and d["data"]["parseConfidence"] > 0, "parse free text", d)
    s, d = call("POST", "/rfq/parse", {"rawText": "zzz qqq xxx"}, token=m_tok)
    check(s == 422 and d["error"]["code"] == "PARSE_FAILED", "gibberish → 422 PARSE_FAILED", d)

    cgid = str(uuid.uuid4())
    rfq_body = {"rawText": "10 sheets please", "inputChannel": "APP_TEXT", "matchedCatalogItemId": item["id"],
                "quantity": 10, "unit": "SHEET", "notes": "deliver Industrial Area", "clientGeneratedId": cgid}
    s, d = call("POST", "/rfq", rfq_body, token=m_tok)
    check(s == 201 and d["data"]["status"] == "POOLING" and d["data"]["poolId"], "submit RFQ → POOLING", d)
    rfq1 = d["data"]
    s, d = call("POST", "/rfq", rfq_body, token=m_tok)
    check(s == 201 and d["data"]["id"] == rfq1["id"], "idempotent on clientGeneratedId", d)
    pool_id = rfq1["poolId"]

    s, d = call("GET", f"/pools/{pool_id}/progress", token=m_tok)
    check(d["data"]["totalQuantity"] == 10 and d["data"]["percentComplete"] == 20 and d["data"]["contributingManufacturerCount"] == 1, "pool progress", d)
    s, d = call("PUT", f"/rfq/{rfq1['id']}", {"quantity": 15}, token=m_tok)
    check(s == 200 and d["data"]["parsed"]["quantity"] == 15, "edit RFQ quantity", d)
    s, d = call("GET", f"/pools/{pool_id}", token=m_tok)
    check(d["data"]["totalQuantity"] == 15, "pool total follows edit", d)

    s, d = call("POST", "/rfq", {**rfq_body, "clientGeneratedId": None, "quantity": 5}, token=m_tok)
    rfq_c = d["data"]
    s, _ = call("DELETE", f"/rfq/{rfq_c['id']}", token=m_tok)
    s2, d = call("GET", f"/pools/{pool_id}", token=m_tok)
    check(s == 204 and d["data"]["totalQuantity"] == 15, "cancel RFQ removes its quantity", d)

    m2_phone, m2_tok, _, m2_user = register("MANUFACTURER", "Second Maker")
    s, d = call("GET", f"/rfq/{rfq1['id']}", token=m2_tok)
    check(s == 403, "other manufacturer cannot read my RFQ", d)
    s, d = call("POST", "/rfq", {**rfq_body, "clientGeneratedId": None, "quantity": 40}, token=m2_tok)
    check(s == 201 and d["data"]["status"] == "LOCKED", "threshold reached → pool auto-locks", d)
    s, d = call("PUT", f"/rfq/{rfq1['id']}", {"quantity": 1}, token=m_tok)
    check(s == 409 and d["error"]["code"] == "POOL_ALREADY_LOCKED", "edit after lock → 409", d)
    s, d = call("DELETE", f"/rfq/{rfq1['id']}", token=m_tok)
    check(s == 409, "cancel after lock → 409", d)
    s, d = call("GET", f"/pools?catalogItemId={item['id']}&status=LOCKED", token=m_tok)
    check(len(d["data"]) == 1 and d["data"][0]["status"] == "LOCKED", "pools filter by catalogItemId+status", d)

    # ---------------- Orders ----------------
    print("\n[orders]")
    s, d = call("GET", "/orders/mine", token=m_tok)
    order = next(o for o in d["data"] if o["poolId"] == pool_id)
    check(order["status"] == "AWAITING_PAYMENT" and order["totalAmount"] == 55 * 800, "order created at bulk price", order)
    mine = order["myContribution"]
    check(mine and mine["quantity"] == 15 and mine["amountDue"] == 15 * 800 and mine["paymentStatus"] == "PENDING", "my contribution", mine)
    check(order.get("contributions") is None, "manufacturer does not see other buyers' contributions", order)
    s, d = call("GET", "/orders/supplier", token=s_tok)
    sorder = next(o for o in d["data"] if o["id"] == order["id"])
    check(len(sorder["contributions"]) == 2, "supplier sees all contributions", sorder)
    s, d = call("GET", f"/orders/{order['id']}", token=other_tok)
    check(s == 403, "unrelated supplier cannot view order", d)

    s, d = call("PUT", f"/orders/{order['id']}/status", {"status": "FULFILLED"}, token=s_tok)
    check(s == 400, "supplier cannot fulfil an unpaid order", d)
    s, d = call("POST", f"/orders/{order['id']}/contributions/{mine['id']}/confirm-delivery", token=m_tok)
    check(s == 400, "cannot confirm delivery before dispatch", d)

    s, d = call("GET", f"/trust-score/{m_user['id']}", token=m_tok)
    check(s == 200 and d["data"]["score"] is None and "formula" in d["data"], "trust score (no history)", d)

    if ADMIN_PHONE and ADMIN_PASSWORD:
        print("\n[admin]")
        s, d = call("POST", "/auth/login", {"phoneNumber": ADMIN_PHONE, "password": ADMIN_PASSWORD})
        check(s == 200 and d["data"]["user"]["role"] == "ADMIN", "admin login", d)
        a_tok = d["data"]["accessToken"]
        s, d = call("GET", "/admin/dashboard/stats", token=a_tok)
        check(s == 200 and {"totalUsers", "activePools", "ordersThisMonth", "gmvThisMonth"} <= set(d["data"]), "dashboard stats", d)
        s, d = call("GET", "/admin/dashboard/stats", token=m_tok)
        check(s == 403, "non-admin blocked from admin", d)
        s, d = call("GET", "/admin/users?role=SUPPLIER&pageSize=5", token=a_tok)
        check(s == 200 and all(u["role"] == "SUPPLIER" for u in d["data"]), "admin users filter", d)
        s, d = call("GET", "/admin/orders?status=AWAITING_PAYMENT", token=a_tok)
        check(s == 200 and any(o["id"] == order["id"] for o in d["data"]), "admin orders filter", d)

        # Admin override marks it paid (stand-in until the payments module lands)
        s, d = call("PUT", f"/orders/{order['id']}/status", {"status": "PAID"}, token=a_tok)
        check(s == 200 and d["data"]["status"] == "PAID", "admin override → PAID", d)
        s, d = call("PUT", f"/orders/{order['id']}/status", {"status": "FULFILLED"}, token=s_tok)
        check(s == 200 and d["data"]["status"] == "FULFILLED", "supplier marks FULFILLED", d)
        s, d = call("POST", f"/orders/{order['id']}/contributions/{mine['id']}/confirm-delivery", token=m2_tok)
        check(s in (403, 404), "cannot confirm someone else's contribution", d)
        s, d = call("POST", f"/orders/{order['id']}/contributions/{mine['id']}/confirm-delivery", token=m_tok)
        check(s == 200 and d["data"]["deliveryConfirmed"] is True, "manufacturer confirms delivery", d)
        s, d = call("GET", f"/rfq/{rfq1['id']}", token=m_tok)
        check(d["data"]["status"] == "FULFILLED", "RFQ → FULFILLED", d)
        s, d = call("GET", f"/trust-score/{m_user['id']}", token=m_tok)
        check(d["data"]["score"] == 100 and d["data"]["fulfilledOrders"] == 1, "trust score updated", d)

        s, d = call("GET", "/orders/mine", token=m2_tok)
        m2c = next(o for o in d["data"] if o["id"] == order["id"])["myContribution"]
        call("POST", f"/orders/{order['id']}/contributions/{m2c['id']}/confirm-delivery", token=m2_tok)
        s, d = call("GET", f"/orders/{order['id']}", token=s_tok)
        check(d["data"]["status"] == "DELIVERED", "all confirmations → DELIVERED", d)
        s, d = call("GET", f"/trust-score/{s_user['id']}", token=s_tok)
        check(d["data"]["score"] == 100, "supplier trust score", d)

        # Manual lock + cancellation path
        item2 = call("POST", "/catalog", {**item_body, "name": item_body["name"] + " B"}, token=s_tok)[1]["data"]
        r = call("POST", "/rfq", {**rfq_body, "clientGeneratedId": None, "matchedCatalogItemId": item2["id"], "quantity": 3}, token=m_tok)[1]["data"]
        s, d = call("POST", f"/pools/{r['poolId']}/lock", token=s_tok)
        check(s == 403, "supplier cannot lock pool", d)
        s, d = call("POST", f"/pools/{r['poolId']}/lock", token=a_tok)
        check(s == 200 and d["data"]["pool"]["status"] == "LOCKED" and d["data"]["orderId"], "admin locks pool → order", d)
        oid = d["data"]["orderId"]
        s, d = call("POST", f"/pools/{r['poolId']}/lock", token=a_tok)
        check(s == 409 and d["error"]["code"] == "POOL_ALREADY_LOCKED", "double lock → 409", d)
        s, d = call("PUT", f"/orders/{oid}/status", {"status": "CANCELLED"}, token=s_tok)
        check(s == 200 and d["data"]["status"] == "CANCELLED", "supplier cancels unpaid order", d)
        s, d = call("GET", f"/rfq/{r['id']}", token=m_tok)
        check(d["data"]["status"] == "CANCELLED", "cancelled order cancels RFQs", d)
        s, d = call("GET", f"/trust-score/{m_user['id']}", token=m_tok)
        check(d["data"]["cancelledOrders"] == 1 and d["data"]["score"] == 50, "unpaid cancellation counts against buyer", d)

        s, d = call("PUT", f"/admin/users/{m2_user['id']}/status", {"status": "SUSPENDED"}, token=a_tok)
        check(s == 200 and d["data"]["isActive"] is False, "admin suspends user", d)
        s, d = call("GET", "/users/me", token=m2_tok)
        check(s == 403, "suspended user blocked", d)
        s, d = call("POST", "/auth/register-sms-only", {"fullName": "Esther N", "phoneNumber": phone(), "role": "MANUFACTURER", "county": "Kiambu", "accountType": "SMS_ONLY"}, token=a_tok)
        check(s == 201 and d["data"]["user"]["accountType"] == "SMS_ONLY", "register-sms-only (admin)", d)
    else:
        print("\n  skip  admin checks (set ADMIN_PHONE / ADMIN_PASSWORD)")

    s, d = call("POST", "/auth/register-sms-only", {"fullName": "No Auth", "phoneNumber": phone()})
    check(s in (401, 403), "register-sms-only requires internal key or admin", d)
    if INTERNAL_KEY:
        s, d = call("POST", "/auth/register-sms-only", {"fullName": "USSD User", "phoneNumber": phone()}, headers={"X-Internal-Key": INTERNAL_KEY})
        check(s == 201, "register-sms-only with X-Internal-Key", d)

    s, _ = call("POST", "/auth/logout", {"refreshToken": m_refresh}, token=m_tok)
    s2, d = call("POST", "/auth/refresh", {"refreshToken": m_refresh})
    check(s == 204 and s2 == 401, "logout revokes refresh token", d)

    print(f"\nAll {passed} checks passed.")


if __name__ == "__main__":
    main()
