"""
Quick local test — sends a fake GHL payload to the running vercel dev server.
Run: python test_webhook.py
(Requires: vercel dev running on port 3000, and a .env file with FTP creds)
"""
import json
import urllib.request

SAMPLE_PAYLOAD = {
    "id":               "abc123",
    "first_name":       "Jane",
    "last_name":        "Smith",
    "email":            "jane.smith@example.com",
    "phone":            "+15551234567",
    "company_name":     "Acme Corp",
    "net_loan":         "75000",
    "referrer":         "GHL",
    "referral_method":  "GHL Advertising",
    "lead_status":      "",
    "loan_information": "Home purchase",
}

body = json.dumps(SAMPLE_PAYLOAD).encode()
req = urllib.request.Request(
    "http://localhost:3000/api/webhook",
    data=body,
    headers={"Content-Type": "application/json"},
    method="POST",
)

with urllib.request.urlopen(req) as resp:
    print(f"Status: {resp.status}")
    print(resp.read().decode())
