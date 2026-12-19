"""Run interactively over SSH from the modern deployment directory."""
import getpass
import json
import os
import smtplib
import ssl
import sys
import tempfile
from pathlib import Path

if not sys.stdin.isatty() or Path.cwd() != Path("/opt/mapmytree/modern"):
    sys.exit("Use the interactive VPS setup terminal.")
os.umask(0o077)
target = Path("private/smtp.json")
if target.exists():
    sys.exit("Mail configuration already exists. No changes made.")
sender = "maps@climatecareafrica.org"
print("Climate Care | Outgoing mail setup on the VPS")
print("Use the SMTP server and credentials issued by your email provider.")
host = input("SMTP hostname: ").strip()
port = input("Port [587 STARTTLS or 465 SSL, default 587]: ").strip() or "587"
if not host or port not in ("465", "587"):
    sys.exit("Invalid hostname or port. Nothing saved.")
user = input(f"SMTP username [{sender}]: ").strip() or sender
password = getpass.getpass("SMTP password or app password (hidden): ")
if not password:
    sys.exit("No password entered.")
context = ssl.create_default_context()
try:
    client = (smtplib.SMTP_SSL(host, 465, timeout=20, context=context)
              if port == "465" else smtplib.SMTP(host, 587, timeout=20))
    with client:
        if port == "587":
            client.starttls(context=context)
        client.login(user, password)
except Exception as error:
    sys.exit(f"Connection or login failed ({type(error).__name__}). Nothing saved.")
with tempfile.NamedTemporaryFile(mode="w", dir="private", delete=False) as f:
    try:
        json.dump(dict(host=host, port=int(port), username=user,
                       password=password, sender=sender), f)
        f.flush()
        os.link(f.name, target)
    finally:
        os.unlink(f.name)
print("SMTP login passed. Configuration saved privately. No email sent.")
