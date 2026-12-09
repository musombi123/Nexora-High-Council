"""Invoke the authenticated Council automation endpoint from Render Cron."""

from __future__ import annotations

import json
import os
import sys
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen


def main() -> int:
    base_url = os.environ.get("API_BASE_URL", "").strip().rstrip("/")
    token = os.environ.get("AUTOMATION_JOB_TOKEN", "").strip()

    if not base_url.startswith("https://"):
        print("API_BASE_URL must be an HTTPS URL.", file=sys.stderr)
        return 2
    if not token:
        print("AUTOMATION_JOB_TOKEN is not configured.", file=sys.stderr)
        return 2

    request = Request(
        f"{base_url}/api/v1/automation/run",
        data=b"",
        headers={"X-Automation-Job-Token": token, "Accept": "application/json"},
        method="POST",
    )

    try:
        with urlopen(request, timeout=45) as response:
            payload = response.read().decode("utf-8")
            print(json.dumps(json.loads(payload), sort_keys=True))
            return 0
    except HTTPError as exc:
        # Never print request headers or the automation credential.
        detail = exc.read().decode("utf-8", errors="replace")[:1000]
        print(f"Automation endpoint returned HTTP {exc.code}: {detail}", file=sys.stderr)
        return 1
    except (URLError, TimeoutError, ValueError) as exc:
        print(f"Automation request failed: {type(exc).__name__}: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
