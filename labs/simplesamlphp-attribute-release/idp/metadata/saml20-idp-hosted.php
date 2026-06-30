<?php
// SPDX-License-Identifier: Apache-2.0
// Copyright 2026 Pradeep Thiyagarajan
//
// Hosted IdP metadata for RFIC-LAB-02 (SSP-04). Binds the SAML 2 IdP to the
// synthetic exampleauth source and releases attributes using URI NameFormat
// (SSP-05). Signing key/cert are generated locally at container start.

$metadata['__DYNAMIC:1__'] = [
    'host' => '__DEFAULT__',

    'privatekey' => 'server.key',
    'certificate' => 'server.crt',

    // Synthetic users + attributes defined in config/authsources.php.
    'auth' => 'example-userpass',

    // Emit SAML attributes with the interoperable URI NameFormat so attribute
    // Names are the eduPerson/voPerson OIDs the RFIC bridge maps.
    'attributes.NameFormat' => 'urn:oasis:names:tc:SAML:2.0:attrname-format:uri',
    'authproc' => [],
];
