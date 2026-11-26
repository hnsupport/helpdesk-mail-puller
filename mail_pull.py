"""
Pulls UNREAD helpdesk emails from Gmail (IMAP) and hands each one to the helpdesk website over HTTPS.
It runs inside GitHub Actions. All settings come from GitHub Secrets - nothing secret is written in this file.
It prints only counts, never names, subjects or email text.
"""
import imaplib
import os
import sys
import urllib.error
import urllib.request

IMAP_HOST = os.environ.get("IMAP_HOST", "imap.gmail.com")
IMAP_USER = os.environ["IMAP_USER"]
IMAP_PASSWORD = os.environ["IMAP_PASSWORD"].replace(" ", "")   # Gmail shows app passwords with spaces; they are not needed
APP_URL = os.environ["APP_URL"].strip().rstrip("/")            # e.g. https://yourname.pythonanywhere.com
TOKEN = os.environ["INGEST_TOKEN"]
MAX_PER_RUN = 25                                               # the rest are picked up by the next run


def deliver(raw_email):
    """Sends one email to the website. Returns the HTTP status code."""
    req = urllib.request.Request(
        APP_URL + "/internal/ingest", data=raw_email, method="POST",
        headers={"X-Ingest-Token": TOKEN, "Content-Type": "message/rfc822"})
    with urllib.request.urlopen(req, timeout=90) as resp:
        return resp.status


def main():
    box = imaplib.IMAP4_SSL(IMAP_HOST, 993)
    box.login(IMAP_USER, IMAP_PASSWORD)
    box.select("INBOX")
    _, data = box.search(None, "UNSEEN")
    unread = data[0].split()
    print(f"{len(unread)} unread email(s) found")
    failed = 0
    for num in unread[:MAX_PER_RUN]:
        _, raw = box.fetch(num, "(BODY.PEEK[])")      # PEEK = do not mark as read until the website has accepted it
        try:
            if deliver(raw[0][1]) == 200:
                box.store(num, "+FLAGS", "\\Seen")    # only now is it marked as read
            else:
                failed += 1
        except urllib.error.HTTPError as ex:
            failed += 1
            print("The website refused one email: HTTP", ex.code)
        except Exception as ex:                       # network trouble, website asleep, etc.
            failed += 1
            print("Could not deliver one email:", type(ex).__name__)
    box.logout()
    done = min(len(unread), MAX_PER_RUN) - failed
    print(f"Delivered {done}, failed {failed}")
    sys.exit(1 if failed else 0)                      # a red run makes GitHub email you


if __name__ == "__main__":
    main()
