#task-24

import logging
import re

from config import get_external_api_token, get_log_level


class SensitiveDataFilter(logging.Filter):
    def filter(self, record):
        msg = record.getMessage()
        token = get_external_api_token()
        if token and token in msg:
            msg = msg.replace(token, "[REDACTED]")
        msg = re.sub(r"(Bearer\s+)\S+", r"\1[REDACTED]", msg, flags=re.IGNORECASE)
        if msg != record.getMessage():
            record.msg = msg
            record.args = ()
        return True


def get_logger(name):
    logger = logging.getLogger(name)
    level = getattr(logging, get_log_level(), logging.INFO)
    logger.setLevel(level)

    if not logger.handlers:
        handler = logging.StreamHandler()
        handler.setFormatter(
            logging.Formatter("%(asctime)s | %(levelname)s | %(name)s | %(message)s")
        )
        handler.addFilter(SensitiveDataFilter())
        logger.addHandler(handler)
        logger.propagate = False

    return logger
