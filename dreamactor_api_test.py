#!/usr/bin/env python3
"""Minimal DreamActor M2.0 API test script.

Docs used:
- https://docs.byteplus.com/en/docs/byteplus-vision/dreamactor-m2-0-api-document
- https://docs.byteplus.com/en/docs/byteplus-platform/reference-how-to-calculate-a-signature
"""

from __future__ import annotations

import argparse
import hashlib
import hmac
import json
import os
import sys
import time
from datetime import datetime, timezone
from typing import Any, Dict
from urllib.parse import quote
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen


ENDPOINT = "https://cv.byteplusapi.com"
HOST = "cv.byteplusapi.com"
SERVICE = "cv"
REGION = "ap-singapore-1"
VERSION = "2024-06-06"
REQ_KEY = "dreamactor_m20_gen_video_cvtob"
ALGORITHM = "HMAC-SHA256"


def _sha256_hex(data: str) -> str:
    return hashlib.sha256(data.encode("utf-8")).hexdigest()


def _hmac_sha256(key: bytes, data: str) -> bytes:
    return hmac.new(key, data.encode("utf-8"), hashlib.sha256).digest()


def _utc_x_date() -> str:
    return datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")


def _canonical_query(params: Dict[str, str]) -> str:
    # RFC3986 encoding and ASCII key ordering.
    encoded = [
        (
            quote(k, safe="-_.~"),
            quote(v, safe="-_.~"),
        )
        for k, v in params.items()
    ]
    encoded.sort(key=lambda kv: kv[0])
    return "&".join(f"{k}={v}" for k, v in encoded)


def _build_auth_headers(
    *,
    ak: str,
    sk: str,
    method: str,
    path: str,
    query: Dict[str, str],
    body: str,
    session_token: str | None,
) -> Dict[str, str]:
    x_date = _utc_x_date()
    short_date = x_date[:8]
    payload_hash = _sha256_hex(body)

    canonical_query = _canonical_query(query)
    signed_headers = "content-type;host;x-content-sha256;x-date"
    canonical_headers = (
        "content-type:application/json\n"
        f"host:{HOST}\n"
        f"x-content-sha256:{payload_hash}\n"
        f"x-date:{x_date}\n"
    )

    canonical_request = "\n".join(
        [
            method,
            path,
            canonical_query,
            canonical_headers,
            signed_headers,
            payload_hash,
        ]
    )

    credential_scope = f"{short_date}/{REGION}/{SERVICE}/request"
    string_to_sign = "\n".join(
        [
            ALGORITHM,
            x_date,
            credential_scope,
            _sha256_hex(canonical_request),
        ]
    )

    # BytePlus doc: kSecret = AccessKey Secret (no extra prefix).
    k_date = _hmac_sha256(sk.encode("utf-8"), short_date)
    k_region = hmac.new(k_date, REGION.encode("utf-8"), hashlib.sha256).digest()
    k_service = hmac.new(k_region, SERVICE.encode("utf-8"), hashlib.sha256).digest()
    k_signing = hmac.new(k_service, b"request", hashlib.sha256).digest()
    signature = hmac.new(k_signing, string_to_sign.encode("utf-8"), hashlib.sha256).hexdigest()

    authorization = (
        f"{ALGORITHM} "
        f"Credential={ak}/{credential_scope}, "
        f"SignedHeaders={signed_headers}, "
        f"Signature={signature}"
    )

    headers = {
        "Host": HOST,
        "Content-Type": "application/json",
        "X-Content-Sha256": payload_hash,
        "X-Date": x_date,
        "Authorization": authorization,
    }
    if session_token:
        headers["X-Security-Token"] = session_token

    return headers


def _post_json(
    *,
    action: str,
    body_obj: Dict[str, Any],
    ak: str,
    sk: str,
    session_token: str | None,
) -> Dict[str, Any]:
    query = {"Action": action, "Version": VERSION}
    path = "/"
    url = f"{ENDPOINT}/?{_canonical_query(query)}"
    body = json.dumps(body_obj, separators=(",", ":"), ensure_ascii=False)
    headers = _build_auth_headers(
        ak=ak,
        sk=sk,
        method="POST",
        path=path,
        query=query,
        body=body,
        session_token=session_token,
    )

    req = Request(url, data=body.encode("utf-8"), method="POST", headers=headers)
    try:
        with urlopen(req, timeout=120) as resp:
            raw = resp.read().decode("utf-8")
            return json.loads(raw)
    except HTTPError as exc:
        error_body = exc.read().decode("utf-8", errors="replace")
        raise RuntimeError(f"HTTP {exc.code} {exc.reason}: {error_body}") from exc
    except URLError as exc:
        raise RuntimeError(f"Network error: {exc.reason}") from exc


def _parse_resp_data(data: Dict[str, Any]) -> Dict[str, Any]:
    resp_data = data.get("resp_data")
    if isinstance(resp_data, dict):
        return resp_data
    if isinstance(resp_data, str) and resp_data:
        try:
            parsed = json.loads(resp_data)
            if isinstance(parsed, dict):
                return parsed
        except json.JSONDecodeError:
            pass
    return {}


def main() -> int:
    parser = argparse.ArgumentParser(description="Test DreamActor M2.0 API")
    parser.add_argument("--image-url", default=os.getenv("DREAMACTOR_IMAGE_URL"))
    parser.add_argument("--video-url", default=os.getenv("DREAMACTOR_VIDEO_URL"))
    parser.add_argument(
        "--cut-first-second",
        default=os.getenv("DREAMACTOR_CUT_FIRST_SECOND", "true"),
        choices=["true", "false"],
        help="Whether to crop first second of result video (default: true)",
    )
    parser.add_argument("--poll-interval", type=int, default=5)
    parser.add_argument("--timeout", type=int, default=900, help="Polling timeout in seconds")
    args = parser.parse_args()

    ak = os.getenv("BYTEPLUS_ACCESS_KEY")
    sk = os.getenv("BYTEPLUS_SECRET_KEY")
    session_token = os.getenv("BYTEPLUS_SESSION_TOKEN")

    missing = [
        name
        for name, value in [
            ("BYTEPLUS_ACCESS_KEY", ak),
            ("BYTEPLUS_SECRET_KEY", sk),
            ("--image-url or DREAMACTOR_IMAGE_URL", args.image_url),
            ("--video-url or DREAMACTOR_VIDEO_URL", args.video_url),
        ]
        if not value
    ]
    if missing:
        print("Missing required values:", file=sys.stderr)
        for item in missing:
            print(f"  - {item}", file=sys.stderr)
        return 2

    submit_body = {
        "req_key": REQ_KEY,
        "image_urls": [args.image_url],
        "video_url": args.video_url,
        "cut_result_first_second_switch": args.cut_first_second == "true",
    }

    print("Submitting DreamActor task...")
    submit_resp = _post_json(
        action="CVSync2AsyncSubmitTask",
        body_obj=submit_body,
        ak=ak,
        sk=sk,
        session_token=session_token,
    )

    code = submit_resp.get("code")
    if code != 10000:
        print(json.dumps(submit_resp, indent=2, ensure_ascii=False), file=sys.stderr)
        raise RuntimeError(f"Submit failed: code={code} message={submit_resp.get('message')}")

    task_id = ((submit_resp.get("data") or {}).get("task_id"))
    if not task_id:
        print(json.dumps(submit_resp, indent=2, ensure_ascii=False), file=sys.stderr)
        raise RuntimeError("Submit succeeded but no task_id returned")

    print(f"Task submitted. task_id={task_id}")

    start = time.time()
    while True:
        if time.time() - start > args.timeout:
            raise TimeoutError(f"Timed out after {args.timeout}s waiting for completion")

        result_resp = _post_json(
            action="CVSync2AsyncGetResult",
            body_obj={"req_key": REQ_KEY, "task_id": task_id},
            ak=ak,
            sk=sk,
            session_token=session_token,
        )

        code = result_resp.get("code")
        if code != 10000:
            print(json.dumps(result_resp, indent=2, ensure_ascii=False), file=sys.stderr)
            raise RuntimeError(f"Query failed: code={code} message={result_resp.get('message')}")

        data = result_resp.get("data") or {}
        status = data.get("status")
        print(f"Task status: {status}")

        if status in {"in_queue", "generating"}:
            time.sleep(args.poll_interval)
            continue

        if status == "done":
            resp_data = _parse_resp_data(data)
            video_url = resp_data.get("video_url")
            if not video_url:
                print(json.dumps(result_resp, indent=2, ensure_ascii=False), file=sys.stderr)
                raise RuntimeError("Task done but no video_url found in data.resp_data")

            print("\nGeneration complete")
            print(f"video_url: {video_url}")
            return 0

        if status in {"not_found", "expired", "canceled"}:
            print(json.dumps(result_resp, indent=2, ensure_ascii=False), file=sys.stderr)
            raise RuntimeError(f"Task ended with status={status}")

        print(json.dumps(result_resp, indent=2, ensure_ascii=False), file=sys.stderr)
        raise RuntimeError(f"Unknown task status: {status}")


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except Exception as exc:
        print(f"Error: {exc}", file=sys.stderr)
        raise SystemExit(1)
