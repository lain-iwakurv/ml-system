#!/usr/bin/env python3
import sys
import smtplib
import requests
from datetime import datetime
from pathlib import Path
import secrets
from email import policy
from email.parser import BytesParser

QUARANTINE_DIR = Path("/var/lib/quarantine/store")
LOG_PATH = Path("/var/log/ml_filter.log")

GATEWAY_HEADER = "X-Gateway-Processed: yes"

DELIVERY_HOST = "127.0.0.1"
DELIVERY_PORT = 10026

ML_URL = "http://127.0.0.1:5000/api/predict"
ML_TIMEOUT = 3.0

THRESHOLD = 0.70



def smtp_deliver(envelope_from: str, rcpt: str, raw: str) -> int:
    try:
        with smtplib.SMTP(DELIVERY_HOST, DELIVERY_PORT, timeout=10) as smtp:
            smtp.sendmail(envelope_from, [rcpt], raw)
        return 0
    except Exception:
        return 75


def add_gateway_header(raw: str) -> str:
    if GATEWAY_HEADER in raw:
        return raw
    return f"{GATEWAY_HEADER}\n{raw}"


def extract_text(raw: str) -> str:
    msg = BytesParser(policy=policy.default).parsebytes(raw.encode("utf-8", errors="replace"))

    subject = msg.get("subject", "") or ""
    parts = []

    if msg.is_multipart():
        for part in msg.walk():
            ctype = part.get_content_type()
            disp = part.get_content_disposition()

            if disp == "attachment":
                continue

            if ctype == "text/plain":
                try:
                    parts.append(part.get_content())
                except Exception:
                    pass
    else:
        if msg.get_content_type() == "text/plain":
            try:
                parts.append(msg.get_content())
            except Exception:
                pass

    body = "\n".join([p for p in parts if p])

    text = f"Subject: {subject}\n\n{body}".strip()

    return text


def add_ml_headers(raw: str, spam, phishing, spam_proba, phishing_proba, decision):

    headers = (
        f"X-ML-Spam: {spam}\n"
        f"X-ML-Phishing: {phishing}\n"
        f"X-ML-Spam-Score: {spam_proba:.6f}\n"
        f"X-ML-Phishing-Score: {phishing_proba:.6f}\n"
        f"X-ML-Decision: {decision}\n"
    )

    return headers + raw


def audit_log(action, envelope_from, rcpt, spam, phishing, spam_proba, phishing_proba, path="-"):

    try:
        ts = datetime.now().isoformat()

        line = (
            f'{ts} action={action} '
            f'from="{envelope_from}" rcpt="{rcpt}" '
            f'spam={spam} spam_p={spam_proba:.4f} '
            f'phish={phishing} phish_p={phishing_proba:.4f} '
            f'stored="{path}"'
        )

        with LOG_PATH.open("a") as f:
            f.write(line + "\n")

    except Exception:
        pass


def ml_decision(text: str):

    try:
        r = requests.post(ML_URL, json={"text": text}, timeout=ML_TIMEOUT)

        if r.status_code != 200:
            return ("TEMPFAIL", None)

        j = r.json()

        spam = int(j.get("spam", 0))
        phishing = int(j.get("phishing", 0))

        spam_proba = float(j.get("spam_proba", 0))
        phishing_proba = float(j.get("phishing_proba", 0))

        decision = "ALLOW"
        block = False

        if spam == 1 or phishing == 1:
            block = True
            decision = "SPAM" if spam_proba >= phishing_proba else "PHISHING"

        meta = {
            "spam": spam,
            "phishing": phishing,
            "spam_proba": spam_proba,
            "phishing_proba": phishing_proba,
            "decision": decision
        }

        return (block, meta)

    except Exception:
        return ("TEMPFAIL", None)


def main():

    try:
        f_idx = sys.argv.index("-f")
        envelope_from = sys.argv[f_idx + 1]
        rcpt = sys.argv[sys.argv.index("--") + 1]
    except Exception:
        sys.exit(75)

    try:
        raw = sys.stdin.read()
    except Exception:
        sys.exit(75)

    if GATEWAY_HEADER in raw:
        rc = smtp_deliver(envelope_from, rcpt, raw)
        sys.exit(0 if rc == 0 else 75)

    raw = add_gateway_header(raw)

    text = extract_text(raw)

    decision, meta = ml_decision(text)

    if decision == "TEMPFAIL":
        sys.exit(75)

    raw = add_ml_headers(
        raw,
        meta["spam"],
        meta["phishing"],
        meta["spam_proba"],
        meta["phishing_proba"],
        meta["decision"]
    )

    if decision in ["SPAM", "PHISHING"]:

        try:

            QUARANTINE_DIR.mkdir(parents=True, exist_ok=True)

            msg_id = datetime.now().strftime("%Y%m%d%H%M%S") + "_" + secrets.token_hex(6)

            path = QUARANTINE_DIR / f"{msg_id}.eml"

            path.write_text(raw, encoding="utf-8", errors="replace")

            audit_log(
                "QUARANTINE",
                envelope_from,
                rcpt,
                meta["spam"],
                meta["phishing"],
                meta["spam_proba"],
                meta["phishing_proba"],
                str(path)
            )

        except Exception:
            sys.exit(75)

        notice = (
            f"Subject: [QUARANTINE] ML blocked mail stored {msg_id}\n"
            f"To: quarantine@localhost\n"
            f"From: gateway@localhost\n"
            f"\n"
            f"Blocked message for: {rcpt}\n"
            f"Envelope-From: {envelope_from}\n"
            f"Spam score: {meta['spam_proba']:.4f}\n"
            f"Phishing score: {meta['phishing_proba']:.4f}\n"
            f"Stored at: {path}\n"
        )

        smtp_deliver("gateway@localhost", "quarantine@localhost", notice)

        sys.exit(0)

    audit_log(
        "DELIVER",
        envelope_from,
        rcpt,
        meta["spam"],
        meta["phishing"],
        meta["spam_proba"],
        meta["phishing_proba"]
    )

    rc = smtp_deliver(envelope_from, rcpt, raw)

    sys.exit(0 if rc == 0 else 75)


if __name__ == "__main__":
    main()
