import json
import logging
from datetime import datetime, timezone
from flask.logging import default_handler


class JsonFormatter(logging.Formatter):
    def format(self, record):
        entry = {
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "level": record.levelname,
            "application": "leave-api",
            "event": getattr(record, "event", "application_message"),
            "message": record.getMessage(),
        }
        for field in ("actor_id", "request_id", "cache", "path", "environment"):
            value = getattr(record, field, None)
            if value is not None:
                entry[field] = value
        if record.exc_info:
            entry["exception"] = self.formatException(record.exc_info)
        return json.dumps(entry, separators=(",", ":"))


def configure_logging(app):
    if default_handler in app.logger.handlers:
        app.logger.removeHandler(default_handler)
    if not app.logger.handlers:
        handler = logging.StreamHandler()
        handler.setFormatter(JsonFormatter())
        app.logger.addHandler(handler)
    app.logger.setLevel(logging.INFO)
    app.logger.propagate = False