"""Hide invitation credentials in Django and Daphne console messages."""
import logging
import re


class ConsoleFormatter(logging.Formatter):
    invitation = re.compile(r'(/(?:onboarding/invitations|accept-invite)/)[^/\s?]+')

    def format(self, record):
        return self.invitation.sub(r'\1[redacted]', super().format(record))
