<?php
// SPDX-License-Identifier: Apache-2.0
// Copyright 2026 Pradeep Thiyagarajan
//
// Synthetic authentication source for RFIC-LAB-02. All users, identifiers,
// emails, and entitlements are fictional example.org values for a disposable
// local lab. Attributes use SAML 2 URI NameFormat OID names (SSP-05) so the RFIC
// SAML bridge maps them onto the claim contract. No real person, institution,
// federation, secret, or credential is present.
//
// Persona behaviours proven by the bridge + runtime smoke:
//   alice-researcher    valid id + group entitlement      -> group accepted
//   bob-admin           valid id + role entitlement        -> role preserved
//   carol-no-entitlement valid id, no entitlement          -> valid-empty authz
//   dave-missing-id     no voPersonID                      -> fail closed
//   erin-resource       valid id + :res: capability        -> not a group
//   frank-unknown       valid id + foreign-namespace group -> no local group

$config = [
    'example-userpass' => [
        'exampleauth:UserPass',
        'users' => [
            'alice-researcher:change-me-local-only' => [
                'urn:oid:1.3.6.1.4.1.25178.4.1.6' => ['alice-researcher@example.org'],
                'urn:oid:0.9.2342.19200300.100.1.3' => ['alice-researcher@example.org'],
                'urn:oid:2.16.840.1.113730.3.1.241' => ['Alice Researcher'],
                'urn:oid:1.3.6.1.4.1.5923.1.1.1.9' => ['member@example.org'],
                'urn:oid:1.3.6.1.4.1.5923.1.1.1.7' => ['urn:geant:helmholtz.de:group:project:team#login.helmholtz.de'],
                'urn:oid:1.3.6.1.4.1.5923.1.1.1.11' => ['https://refeds.org/assurance/IAP/low'],
            ],
            'bob-admin:change-me-local-only' => [
                'urn:oid:1.3.6.1.4.1.25178.4.1.6' => ['bob-admin@example.org'],
                'urn:oid:2.16.840.1.113730.3.1.241' => ['Bob Admin'],
                'urn:oid:1.3.6.1.4.1.5923.1.1.1.7' => ['urn:geant:helmholtz.de:group:project:role=admin#login.helmholtz.de'],
            ],
            'carol-no-entitlement:change-me-local-only' => [
                'urn:oid:1.3.6.1.4.1.25178.4.1.6' => ['carol-no-entitlement@example.org'],
                'urn:oid:0.9.2342.19200300.100.1.3' => ['carol-no-entitlement@example.org'],
                'urn:oid:2.16.840.1.113730.3.1.241' => ['Carol NoEntitlement'],
                'urn:oid:1.3.6.1.4.1.5923.1.1.1.9' => ['affiliate@example.org'],
            ],
            'dave-missing-id:change-me-local-only' => [
                'urn:oid:0.9.2342.19200300.100.1.3' => ['dave-missing-id@example.org'],
                'urn:oid:2.16.840.1.113730.3.1.241' => ['Dave MissingId'],
                'urn:oid:1.3.6.1.4.1.5923.1.1.1.7' => ['urn:geant:helmholtz.de:group:project:team#login.helmholtz.de'],
            ],
            'erin-resource:change-me-local-only' => [
                'urn:oid:1.3.6.1.4.1.25178.4.1.6' => ['erin-resource@example.org'],
                'urn:oid:1.3.6.1.4.1.5923.1.1.1.7' => ['urn:geant:helmholtz.de:res:sensitive-instrument#login.helmholtz.de'],
            ],
            'frank-unknown:change-me-local-only' => [
                'urn:oid:1.3.6.1.4.1.25178.4.1.6' => ['frank-unknown@example.org'],
                'urn:oid:1.3.6.1.4.1.5923.1.1.1.7' => ['urn:geant:example.org:group:rogue:team#authority.example.org'],
            ],
        ],
    ],
];
