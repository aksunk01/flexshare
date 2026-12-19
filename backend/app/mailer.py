"""Stub mailer: no real mail provider is in scope for this phase. Logs the
verification link so a developer can click it manually in development.
"""

import logging

logger = logging.getLogger("flexshare.mailer")


def send_verification_email(to_email: str, token: str) -> None:
    logger.info("verification link for %s: /verify-email?token=%s", to_email, token)
