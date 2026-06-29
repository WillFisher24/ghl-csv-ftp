import csv
import ftplib
import io
import json
import os
from datetime import datetime, timezone
from http.server import BaseHTTPRequestHandler, HTTPServer

CSV_HEADERS = [
    "GHL_ID",
    "First Name",
    "Last Name",
    "Email",
    "Phone Number",
    "Company Name",
    "Net Loan",
    "Referrer",
    "Referral Method",
    "Lead Status",
    "Loan Information",
]


def extract_row(payload: dict) -> dict:
    return {
        "GHL_ID":           payload.get("id", ""),
        "First Name":       payload.get("first_name", ""),
        "Last Name":        payload.get("last_name", ""),
        "Email":            payload.get("email", ""),
        "Phone Number":     payload.get("phone", ""),
        "Company Name":     payload.get("company_name", ""),
        "Net Loan":         payload.get("net_loan", ""),
        "Referrer":         payload.get("referrer", ""),
        "Referral Method":  payload.get("referral_method", ""),
        "Lead Status":      payload.get("lead_status", "NEW"),
        "Loan Information": payload.get("loan_information", ""),
    }


def build_csv(row: dict) -> bytes:
    buf = io.StringIO()
    writer = csv.DictWriter(buf, fieldnames=CSV_HEADERS, lineterminator="\r\n")
    writer.writeheader()
    writer.writerow(row)
    return buf.getvalue().encode("utf-8")


def upload_to_ftp(filename: str, data: bytes) -> str:
    host = os.environ["FTP_HOST"]
    user = os.environ["FTP_USER"]
    password = os.environ["FTP_PASS"]
    directory = os.environ.get("FTP_DIR", "/")
    use_tls = os.environ.get("FTP_TLS", "false").lower() == "true"

    log = []
    FTPClass = ftplib.FTP_TLS if use_tls else ftplib.FTP
    with FTPClass() as ftp:
        ftp.connect(host, int(os.environ.get("FTP_PORT", 21)))
        log.append(f"connected to {host}")
        ftp.login(user, password)
        log.append(f"logged in as {user}")
        if use_tls:
            ftp.prot_p()
        ftp.cwd(directory)
        log.append(f"cwd: {ftp.pwd()}")
        response = ftp.storbinary(f"STOR {filename}", io.BytesIO(data))
        log.append(f"STOR response: {response}")
        log.append(f"files in dir: {ftp.nlst()}")
    return " | ".join(log)


class WebhookHandler(BaseHTTPRequestHandler):
    def do_POST(self):
        try:
            length = int(self.headers.get("Content-Length", 0))
            body = self.rfile.read(length)
            payload = json.loads(body)
        except Exception as e:
            self._respond(400, f"Bad request: {e}")
            return

        secret = os.environ.get("WEBHOOK_SECRET", "")
        if secret and self.headers.get("X-Ghl-Signature", "") != secret:
            self._respond(401, "Unauthorized")
            return

        try:
            row = extract_row(payload)
            csv_data = build_csv(row)

            ghl_id = row["GHL_ID"] or "unknown"
            ts = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
            filename = f"lead_{ghl_id}_{ts}.csv"

            ftp_log = upload_to_ftp(filename, csv_data)
            print(f"[OK] {filename} | {ftp_log}", flush=True)
            self._respond(200, f"OK: uploaded {filename}\nFTP: {ftp_log}")
        except KeyError as e:
            self._respond(500, f"Missing env var: {e}")
        except ftplib.all_errors as e:
            self._respond(500, f"FTP error: {e}")
        except Exception as e:
            self._respond(500, f"Error: {e}")

    def do_GET(self):
        self._respond(200, "GHL CSV FTP webhook is running.")

    def _respond(self, status: int, message: str) -> None:
        print(f"[{status}] {message}", flush=True)
        body = message.encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "text/plain")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, *args):
        pass


if __name__ == "__main__":
    port = int(os.environ.get("PORT", 8080))
    server = HTTPServer(("0.0.0.0", port), WebhookHandler)
    print(f"Listening on port {port}", flush=True)
    server.serve_forever()
