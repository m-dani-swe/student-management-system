"""Sends e-mail. Settings come from mail_config.json or MAIL_* environment variables.

If nothing is set up, the message is printed in the server window instead, so the
reset feature can still be tried out on a single computer.
"""

import json
import os
import smtplib
import ssl
import threading
from email.message import EmailMessage

BASE = os.path.dirname(os.path.abspath(__file__))
CONFIG_FILE = os.path.join(BASE, "mail_config.json")
THREADED = True  # tests switch this off


def load_config():
    config = {}
    if os.path.exists(CONFIG_FILE):
        try:
            with open(CONFIG_FILE, "r", encoding="utf-8") as file:
                config = json.load(file)
        except (OSError, ValueError):
            print("WARNING: mail_config.json could not be read.")
    for key in ("host", "port", "username", "password", "sender", "security", "base_url"):
        value = os.environ.get("MAIL_" + key.upper())
        if value:
            config[key] = value
    return config


def is_configured():
    config = load_config()
    return bool(config.get("host") and config.get("sender"))


def _deliver(to, subject, body):
    config = load_config()
    if not (config.get("host") and config.get("sender")):
        print("\n--- E-mail is not set up, so this message was NOT sent. It would have said: ---")
        print(f"To: {to}\nSubject: {subject}\n\n{body}\n--- end of message ---\n")
        return

    message = EmailMessage()
    message["From"] = config["sender"]
    message["To"] = to
    message["Subject"] = subject
    message.set_content(body)

    security = str(config.get("security", "starttls")).lower()
    port = int(config.get("port") or (465 if security == "ssl" else 587))
    context = ssl.create_default_context()
    try:
        if security == "ssl":
            server = smtplib.SMTP_SSL(config["host"], port, timeout=20, context=context)
        else:
            server = smtplib.SMTP(config["host"], port, timeout=20)
        with server:
            if security == "starttls":
                server.starttls(context=context)
            if config.get("username"):
                server.login(config["username"], config.get("password", ""))
            server.send_message(message)
    except Exception as error:  # never crash the page because of a mail problem
        print(f"WARNING: could not send e-mail to {to}: {error}")


def send_mail(to, subject, body):
    """Send in the background so the page does not wait for the mail server."""
    if THREADED:
        threading.Thread(target=_deliver, args=(to, subject, body), daemon=True).start()
    else:
        _deliver(to, subject, body)
