#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
# Copyright 2026 Pradeep Thiyagarajan
"""RFIC-LAB-05 identity gateway -- a minimal authenticating reverse proxy.

This is the reusable reverse-proxy identity pattern. For each request it:

  1. determines the *already-authenticated* identity (in the lab, selected by the
     non-identity control header `X-Lab-Persona`, standing in for whatever the
     proxy's real authenticator would have established);
  2. strips ALL client-supplied managed identity headers (anti-spoof) via the
     RFIC helper;
  3. computes trusted identity headers from the persona's federation claims via
     `build_identity_headers`, failing closed when no durable subject exists;
  4. forwards to the neutral upstream echo with only the cleaned client headers
     plus the trusted RFIC headers.

It never forwards or persists a password, token, or session cookie. It claims no
compatibility with any specific product -- the upstream is a generic echo app.
"""
from __future__ import annotations

import json
import os
import sys
import urllib.request
from http.server import BaseHTTPRequestHandler, HTTPServer
from urllib.error import URLError

sys.path.insert(0, "/app/src")

from research_federation_iam import (  # noqa: E402
    MissingRequiredClaim,
    ProxyIdentityConfig,
    build_identity_headers,
    strip_spoofed_identity_headers,
)

ECHO_URL = os.environ.get("RFIC_ECHO_URL", "http://echo:8080/")
CONFIG = ProxyIdentityConfig()

# Synthetic "authenticated" identities. In production the proxy's authenticator
# supplies these claims; here they are fixed and selected by X-Lab-Persona.
PERSONAS = {
    "alice": {
        "voperson_id": "alice@login.example.org",
        "preferred_username": "alice-mutable",
        "email": "alice@example.org",
        "name": "Alice Researcher",
        "eduperson_entitlement": [
            "urn:geant:helmholtz.de:group:project:team#login.helmholtz.de"
        ],
    },
    "bob": {
        "voperson_id": "bob@login.example.org",
        "email": "bob@example.org",
        "name": "Bob Admin",
        "eduperson_entitlement": [
            "urn:geant:helmholtz.de:group:project:role=admin#login.helmholtz.de"
        ],
    },
    # No durable subject -> the gateway must fail closed.
    "ghost": {"email": "ghost@example.org", "name": "No Subject"},
}

_HOP_BY_HOP = {"host", "content-length", "connection", "x-lab-persona"}


class Gateway(BaseHTTPRequestHandler):
    def _handle(self) -> None:
        persona = self.headers.get("X-Lab-Persona", "")
        claims = PERSONAS.get(persona)
        if claims is None:
            self.send_error(401, "no authenticated persona")
            return

        inbound = {k: v for k, v in self.headers.items()}
        cleaned = strip_spoofed_identity_headers(inbound, CONFIG)

        try:
            identity = build_identity_headers(claims, CONFIG)
        except MissingRequiredClaim:
            self.send_error(403, "fail closed: no durable subject")
            return

        forward = {k: v for k, v in cleaned.items() if k.lower() not in _HOP_BY_HOP}
        forward.update(identity)

        try:
            req = urllib.request.Request(ECHO_URL, headers=forward)
            with urllib.request.urlopen(req, timeout=10) as resp:  # noqa: S310 - local lab.
                body = resp.read()
        except URLError as exc:
            self.send_error(502, f"upstream error: {exc}")
            return

        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    do_GET = _handle
    do_POST = _handle

    def log_message(self, *args: object) -> None:
        return


if __name__ == "__main__":
    HTTPServer(("0.0.0.0", 8080), Gateway).serve_forever()
