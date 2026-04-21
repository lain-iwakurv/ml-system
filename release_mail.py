#!/usr/bin/env python3
import argparse
import smtplib
from pathlib import Path
from datetime import datetime
import shutil
import re
from email import policy
from email.parser import BytesParser

DELIVERY_HOST = "127.0.0.1"
DELIVERY_PORT = 10026
RELEASED_DIR = Path("/var/lib/quarantine/released")
LOG_PATH = Path("/var/log/ml_filter.log")

def log(line: str) -> None:
    try:
        LOG_PATH.parent.mkdir(parents=True, exist_ok=True)
        with LOG_PATH.open("a", encoding="utf-8") as f:
            f.write(line.rstrip() + "\n")
    except Exception:
        pass

def extract_headers(raw_bytes: bytes):
    msg = BytesParser(policy=policy.default).parsebytes(raw_bytes)
    env_from = msg.get("Return-Path") or msg.get("From") or "gateway@localhost"
    env_from = str(env_from).strip()
    m = re.search(r"<([^>]+)>", env_from)
    if m:
        env_from = m.group(1)

    to_hdr = msg.get("To") or ""
    to_hdr = str(to_hdr).strip()
    m2 = re.search(r"([A-Za-z0-9._%+\-]+@[A-Za-z0-9.\-]+\.[A-Za-z]{2,}|[A-Za-z0-9._%+\-]+@localhost)", to_hdr)
    rcpt = m2.group(1) if m2 else "madi@localhost" #алтош тут замени на свой хост
    return env_from, rcpt

'''
dont forgot
'''
def smtp_deliver(envelope_from: str, rcpt: str, raw_bytes: bytes) -> None:
    with smtplib.SMTP(DELIVERY_HOST, DELIVERY_PORT, timeout=15) as smtp:
        smtp.sendmail(envelope_from, [rcpt], raw_bytes)

def main():
    p = argparse.ArgumentParser(description="Release quarantined .eml to recipient via delivery postfix (10026).")
    p.add_argument("path", help="Path to .eml in quarantine store")
    p.add_argument("--to", dest="rcpt", help="Override recipient (e.g. madi@localhost)")
    p.add_argument("--from", dest="env_from", help="Override envelope-from")
    args = p.parse_args()

    eml = Path(args.path)
    raw = eml.read_bytes()

    env_from, rcpt = extract_headers(raw)
    if args.env_from:
        env_from = args.env_from
    if args.rcpt:
        rcpt = args.rcpt

    smtp_deliver(env_from, rcpt, raw)

    RELEASED_DIR.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now().strftime("%Y%m%d%H%M%S")
    dst = RELEASED_DIR / f"{eml.stem}_released_{stamp}.eml"
    try:
        shutil.move(str(eml), str(dst))
    except Exception:
        pass

    log(f'{datetime.now().isoformat()} action=release file="{eml.name}" to="{rcpt}" from="{env_from}"')

if __name__ == "__main__":
    main()
