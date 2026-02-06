# DreamActor M2.0 API Test Script

This repository contains a minimal Python script to test BytePlus DreamActor M2.0:

- Submit task: `CVSync2AsyncSubmitTask`
- Poll result: `CVSync2AsyncGetResult`
- Request signing: BytePlus `HMAC-SHA256` (V4-style)

Script file:

- `dreamactor_api_test.py`

## Prerequisites

- Python 3.8+
- A BytePlus account with Vision/DreamActor API access
- Long-term AK/SK (or temporary credentials if you use STS)
- Publicly accessible URL for one input image (`jpg/jpeg/png`)
- Publicly accessible URL for one driving video (`mp4/mov/webm`)

## Quick Start

1. Set credentials and input URLs:

```bash
export BYTEPLUS_ACCESS_KEY="<your_access_key>"
export BYTEPLUS_SECRET_KEY="<your_secret_key>"
export DREAMACTOR_IMAGE_URL="https://example.com/input.jpg"
export DREAMACTOR_VIDEO_URL="https://example.com/driver.mp4"
# Optional for STS only:
# export BYTEPLUS_SESSION_TOKEN="<your_session_token>"
```

2. Run:

```bash
python3 dreamactor_api_test.py
```

3. Or pass URLs directly:

```bash
python3 dreamactor_api_test.py \
  --image-url "https://example.com/input.jpg" \
  --video-url "https://example.com/driver.mp4"
```

## CLI Options

```text
--image-url IMAGE_URL
--video-url VIDEO_URL
--cut-first-second {true,false}   # default: true
--poll-interval POLL_INTERVAL     # default: 5 seconds
--timeout TIMEOUT                 # default: 900 seconds
```

Show help:

```bash
python3 dreamactor_api_test.py --help
```

## What the Script Does

1. Builds a signed request for `POST https://cv.byteplusapi.com/?Action=CVSync2AsyncSubmitTask&Version=2024-06-06`
2. Sends body with `req_key`, `image_urls`, `video_url`, and `cut_result_first_second_switch`
3. Extracts `task_id`
4. Polls `CVSync2AsyncGetResult`
5. Prints final `video_url` when status becomes `done`

## Troubleshooting

### `HTTP 401 Unauthorized`

Common causes:

- Invalid/disabled AK/SK
- Missing service permission for Vision/DreamActor
- Local clock drift (system time not accurate)
- Credentials exported with hidden spaces/newlines
- Using STS credentials but missing `BYTEPLUS_SESSION_TOKEN`

### `Task status: not_found / expired / canceled`

- Task expired (docs mention task retention limits)
- Task ID invalid or too old
- Upstream task canceled by service

### URL/content issues

- Ensure image/video URLs are public and downloadable by BytePlus
- Ensure media formats and size/resolution constraints match DreamActor docs

## Security Notes

- Do not hardcode AK/SK in source files.
- Use environment variables.
- Rotate keys if they are ever shared in chat, logs, or screenshots.

## References

- DreamActor M2.0 API document:
  https://docs.byteplus.com/en/docs/byteplus-vision/dreamactor-m2-0-api-document
- Common parameters:
  https://docs.byteplus.com/en/docs/byteplus-platform/reference-common-parameters
- Signature algorithm:
  https://docs.byteplus.com/en/docs/byteplus-platform/reference-how-to-calculate-a-signature
- Vision HTTP request sample:
  https://docs.byteplus.com/en/docs/byteplus-vision/http_request_sample
