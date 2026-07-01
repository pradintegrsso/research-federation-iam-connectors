<?php
// SPDX-License-Identifier: Apache-2.0
// Copyright 2026 Pradeep Thiyagarajan
//
// RFIC-LAB-06 remote SP trust: the IdP trusts SATOSA's SAML2 backend as an SP.
// entityID and ACS match satosa/proxy_conf.yaml (BASE) + satosa/plugins/
// backends/saml2_backend.yaml (name: Saml2, entityid template) exactly.
//
// Fully static and certificate-free by design (see idp-overlay/config.php for
// why): no AuthnRequest signature validation, no assertion encryption. This
// mirrors the trust posture LAB-02 already uses for its own synthetic SP in
// labs/simplesamlphp-attribute-release/idp/metadata/saml20-sp-remote.php.

$metadata['https://satosa.localtest.me:8443/Saml2/proxy_saml2_backend.xml'] = [
    'AssertionConsumerService' => [
        [
            'Location' => 'https://satosa.localtest.me:8443/Saml2/acs/post',
            'Binding' => 'urn:oasis:names:tc:SAML:2.0:bindings:HTTP-POST',
        ],
    ],
    'NameIDFormat' => 'urn:oasis:names:tc:SAML:2.0:nameid-format:transient',

    'validate.authnrequest' => false,
    'saml20.sign.assertion' => true,
    'assertion.encryption' => false,

    'attributes.NameFormat' => 'urn:oasis:names:tc:SAML:2.0:attrname-format:uri',
];
