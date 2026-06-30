<?php
// SPDX-License-Identifier: Apache-2.0
// Copyright 2026 Pradeep Thiyagarajan
//
// Local-only SimpleSAMLphp IdP configuration for RFIC-LAB-02.
// No production federation, no real institution, no real secrets. Every value
// here is synthetic and intended for a disposable local lab only.

$config = [
    'baseurlpath' => 'http://idp.localtest.me:8081/',
    'certdir' => 'cert',
    'loggingdir' => 'log',
    'datadir' => 'data',
    'tempdir' => '/var/simplesamlphp/cache',

    // Synthetic, non-secret. Lab is disposable; this is not a credential.
    'secretsalt' => 'rfic-lab-local-only-not-a-secret-000000000000',
    'auth.adminpassword' => 'change-me-local-only',

    'enable.saml20-idp' => true,
    'module.enable' => [
        'exampleauth' => true,
        'saml' => true,
    ],

    'store.type' => 'phpsession',

    'metadata.sources' => [
        ['type' => 'flatfile', 'directory' => '/var/simplesamlphp/metadata'],
    ],

    'technicalcontact_name' => 'RFIC Lab (synthetic)',
    'technicalcontact_email' => 'lab@example.org',

    'logging.level' => SimpleSAML\Logger::NOTICE,
    'logging.handler' => 'errorlog',
    'showerrors' => true,
    'errorreporting' => false,
    'debug' => [
        'saml' => false,
        'backtraces' => false,
        'validatexml' => false,
    ],

    'language.default' => 'en',
    'timezone' => 'UTC',
];
