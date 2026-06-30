<?php
// SPDX-License-Identifier: Apache-2.0
// Copyright 2026 Pradeep Thiyagarajan
//
// Remote SP trust for RFIC-LAB-02 (SSP-06). The only trusted SP is the
// synthetic RFIC test client used by the local smoke script. There is no
// federation metadata feed, no eduGAIN import, and no production SP. The IdP
// will only release assertions to this single synthetic entity.

$metadata['https://sp.localtest.me/synthetic-rfic-sp'] = [
    'AssertionConsumerService' => [
        [
            'Location' => 'http://sp.localtest.me:8082/acs',
            'Binding' => 'urn:oasis:names:tc:SAML:2.0:bindings:HTTP-POST',
        ],
    ],
    'NameIDFormat' => 'urn:oasis:names:tc:SAML:2.0:nameid-format:transient',

    // The synthetic test client sends no signed AuthnRequest; it is IdP-initiated.
    'validate.authnrequest' => false,
    'saml20.sign.assertion' => true,
    'assertion.encryption' => false,

    'attributes.NameFormat' => 'urn:oasis:names:tc:SAML:2.0:attrname-format:uri',
];
