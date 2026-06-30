# SPDX-License-Identifier: Apache-2.0
# Copyright 2026 Pradeep Thiyagarajan
# Build context is the repo root so the gateway can use the real RFIC helper.
FROM python:3.12-slim
COPY src /app/src
COPY labs/proxy-header-identity/gateway/app.py /app/app.py
EXPOSE 8080
CMD ["python", "/app/app.py"]
