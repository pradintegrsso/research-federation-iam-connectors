<?php
// SPDX-License-Identifier: Apache-2.0
// Copyright 2026 Pradeep Thiyagarajan
//
// RFIC-LAB-06 overlay of the RFIC-LAB-02 SimpleSAMLphp IdP configuration.
// Identical to labs/simplesamlphp-attribute-release/idp/config/config.php
// (SSP-02..06 reused unchanged per canon design implication #5) with exactly
// one addition: a second, LAB-06-owned flatfile metadata source
// (idp-overlay/metadata-lab06/saml20-sp-remote.php) that trusts SATOSA as an
// SP. LAB-02's own idp/ files are never modified.
//
// The added trust entry is fully static (no certificate exchange, no
// AuthnRequest signature validation, no assertion encryption -- the same
// posture LAB-02 already uses for its own synthetic SP). A live metadata
// fetch from the IdP side was considered and rejected: SimpleSAMLphp's `xml`/
// `url` metadata source is instantiated eagerly on every single request that
// touches metadata resolution (confirmed by reading
// MetaDataStorageHandler::__construct + MetaDataStorageSource::parseSources
// in the pinned SimpleSAMLphp 2.5.2 source), and
// MetaDataStorageHandlerXML::__construct hands a possibly-null string to
// SAMLParser::parseDescriptorsString(string $string) -- a strictly-typed
// parameter under `declare(strict_types=1)` -- so an unreachable SATOSA would
// throw a PHP TypeError out of the IdP's own metadata handler, breaking the
// IdP's own healthcheck and deadlocking compose's `depends_on:
// service_healthy` ordering. The static flatfile entry below has no such
// dependency in either direction.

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
        ['type' => 'flatfile', 'directory' => '/var/simplesamlphp/metadata-lab06'],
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
