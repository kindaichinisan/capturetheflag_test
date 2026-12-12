"""Sleigh Relay starter client.

Python 3.10+, standard library only. You may rewrite it in any language: the
relay speaks HTTP(S) + JSON. API.md documents what Silent Night needs. Notes for
each later shift are released when you clear the one before it:

  python relay_client.py --url https://<relay-host> --launch-key DR1-... --stage 1
  python relay_client.py --url https://<relay-host> --launch-key DR1-... --notes
"""
from __future__ import annotations

import argparse
import hashlib
import json
import time
import urllib.error
import urllib.request
import uuid


class Relay:
    def __init__(self, base: str, launch_key: str) -> None:
        self.base = base.rstrip("/")
        self.launch_key = launch_key
        self.access_token = ""
        self.refresh_token = ""

    def request(self, method: str, path: str, body: dict | None = None, headers: dict | None = None):
        data = json.dumps(body).encode() if body is not None else None
        req = urllib.request.Request(self.base + path, data=data, method=method)
        req.add_header("Content-Type", "application/json")
        if self.access_token:
            req.add_header("Authorization", f"Bearer {self.access_token}")
        for k, v in (headers or {}).items():
            req.add_header(k, v)
        try:
            with urllib.request.urlopen(req, timeout=30) as r:
                return r.status, json.loads(r.read() or b"{}")
        except urllib.error.HTTPError as e:
            return e.code, json.loads(e.read() or b"{}")

    def login(self) -> None:
        status, out = self.request("POST", "/v1/auth/login", {"launch_key": self.launch_key})
        if status != 200:
            raise SystemExit(f"login failed: {out}")
        self.access_token = out["access_token"]
        self.refresh_token = out["refresh_token"]
        print(f"self.access_token: {self.access_token}")
        print(f"self.refresh_token: {self.refresh_token}")

    def refresh(self) -> None:
        # print(f"self.refresh_token: {self.refresh_token}")
        status, out = self.request("POST", "/v1/auth/refresh", {"refresh_token": self.refresh_token})
        if status != 200:
            raise SystemExit(f"login failed: {out}")
        self.access_token = out["access_token"]
        self.refresh_token = out["refresh_token"]
        # print(f"self.refresh_token: {self.refresh_token}")


def checksum(nonce: str, item_id: str, payload: dict) -> str:
    canonical = json.dumps(payload, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(f"{nonce}:{item_id}:{canonical}".encode()).hexdigest()


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--url", required=True, help="relay URL from the challenge page")
    ap.add_argument("--launch-key", required=True)
    ap.add_argument("--stage", type=int, default=1)
    ap.add_argument("--notes", action="store_true", help="print the notes for every shift you have unlocked")
    args = ap.parse_args()

    relay = Relay(args.url, args.launch_key)
    if args.notes:                      # read with the launch key: no login, so no running session is disturbed
        status, guide = relay.request("GET", "/v1/guide", headers={"X-Launch-Key": args.launch_key})
        notes = guide.get("notes", []) if status == 200 else []
        print("\n\n".join(n["markdown"] for n in notes) or "No shift notes yet: clear Silent Night first.")
        return
    relay.login()

    status, run = relay.request("POST", "/v1/runs", {"stage": args.stage})
    if status != 201:
        raise SystemExit(f"could not start stage: {run}")
    run_id, nonce = run["run_id"], run["nonce"]
    print(f"run {run_id} started, ends at {run['ends_at']}")

    cursor = 0
    while True:
        status, feed = relay.request("GET", f"/v1/runs/{run_id}/feed?cursor={cursor}")
        if status == 401: #expired token
            relay.refresh()
            status, feed = relay.request("GET", f"/v1/runs/{run_id}/feed?cursor={cursor}")
        if status != 200:
            print("feed error:", status, feed)
            break
        print(f"feed: {feed}")

        for delivery in feed["items"]:
            # wait until the delivery may be acknowledged
            wait = delivery["not_before"] - feed['server_time']

            if wait > 0:
                time.sleep(wait)
            body = {"item_id": delivery["id"], "checksum": checksum(nonce, delivery["id"], delivery["payload"])}
            print(f"body: {body}")
            if status == 401:
                relay.refresh()
            status, out = relay.request("POST", f"/v1/runs/{run_id}/acks", body, {"Idempotency-Key": str(uuid.uuid4())})

            if status == 401:
                relay.refresh()
                status, out = relay.request("POST", f"/v1/runs/{run_id}/acks", body, {"Idempotency-Key": str(uuid.uuid4())})
            print("ack", delivery["id"], status, out)
        cursor = feed["next_cursor"]

        status, state = relay.request("GET", f"/v1/runs/{run_id}")
        if status == 200 and state.get("status") != "running":
            print("run finished:", state)
            break
        time.sleep(2)


if __name__ == "__main__":
    main()
