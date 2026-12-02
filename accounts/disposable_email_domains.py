# Known disposable/temporary email domains, blocked at registration so
# customer accounts (and the order/notification history tied to them)
# aren't built on throwaway addresses. Not exhaustive — new disposable
# services appear constantly — but covers the most common ones.
DISPOSABLE_EMAIL_DOMAINS = {
    "mailinator.com",
    "10minutemail.com",
    "10minutemail.net",
    "guerrillamail.com",
    "guerrillamail.info",
    "guerrillamail.biz",
    "guerrillamail.de",
    "sharklasers.com",
    "temp-mail.org",
    "tempmail.com",
    "tempmail.net",
    "throwawaymail.com",
    "yopmail.com",
    "yopmail.net",
    "getnada.com",
    "trashmail.com",
    "dispostable.com",
    "fakeinbox.com",
    "mailnesia.com",
    "mintemail.com",
    "mohmal.com",
    "moakt.com",
    "emailondeck.com",
    "maildrop.cc",
    "spamgourmet.com",
    "33mail.com",
    "mytemp.email",
    "tempinbox.com",
    "discard.email",
    "mailcatch.com",
}


def is_disposable_email(email):
    domain = email.rsplit("@", 1)[-1].strip().lower()
    return domain in DISPOSABLE_EMAIL_DOMAINS
