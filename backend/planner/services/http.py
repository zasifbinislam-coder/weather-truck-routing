import logging

import requests

from .errors import PlanError

logger = logging.getLogger(__name__)
SESSION = requests.Session()
SESSION.headers["User-Agent"] = "weather-truck-routing/1.0"


def get_json(method: str, url: str, service: str, **kwargs):
    try:
        response = SESSION.request(method, url, timeout=45, **kwargs)
    except requests.RequestException as exc:
        logger.warning("%s request failed: %r", service, exc)
        raise PlanError(f"Could not reach the {service} service. Try again.", 502) from exc
    if response.status_code == 429:
        try:
            reason = str(response.json().get("reason", ""))[:200]
        except (ValueError, AttributeError):
            reason = ""
        logger.warning("%s rate limit: %s", service, reason)
        raise PlanError(f"The {service} service is rate limiting us. {reason or 'Wait a minute and try again.'}", 503)
    if not response.ok:
        raise PlanError(f"The {service} service returned an error ({response.status_code}).", 502)
    try:
        return response.json()
    except ValueError as exc:
        logger.warning("%s sent a non-JSON reply from %s: %r", service, url, response.text[:200])
        raise PlanError(f"The {service} service sent an unreadable reply ({url.split('/')[2]}). Try again.", 502) from exc
