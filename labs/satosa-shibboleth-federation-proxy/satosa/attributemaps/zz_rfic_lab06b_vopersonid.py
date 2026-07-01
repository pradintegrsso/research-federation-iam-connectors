# SPDX-License-Identifier: Apache-2.0
# Copyright 2026 Pradeep Thiyagarajan
from __future__ import annotations

# RFIC-LAB-06b custom pysaml2 attribute-converter map, byte-for-byte reused
# from 6a (`zz_rfic_lab06_vopersonid.py`) under a lab-06b-scoped filename.
# Extends the pinned image's bundled saml_uri.py map with the REFEDS/AARC
# voPersonID OID -- SATOSA's pysaml2 layer needs this regardless of which
# upstream SAML IdP implementation released the assertion.
#
# Empirically required for 6a (2026-07-01). Two separate pysaml2 behaviours
# combine to make this the correct fix, confirmed by feeding a real captured
# assertion straight through `SAMLBackend.sp.parse_authn_request_response()`
# inside the pinned image:
#
# 1. `saml2.attribute_converter.list_to_local()` builds `acsd = dict((a.name_
#    format, a) for a in acs)` -- exactly ONE AttributeConverter object per
#    NameFormat identifier survives (last one loaded wins). voPersonID
#    (`urn:oid:1.3.6.1.4.1.25178.4.1.6`) has no entry in ANY bundled map
#    (`saml2/attributemaps/*.py`) under our IdP's declared NameFormat
#    (`urn:oasis:names:tc:SAML:2.0:attrname-format:uri`) -- it postdates the
#    bundled maps by years -- so `ava_from()` cannot resolve it.
# 2. Setting `sp_config.allow_unknown_attributes: true` alone is NOT enough:
#    it lets the raw OID string survive in `ava`, but SATOSA's own
#    `AttributeMapper._get_nested_attribute_value()` (satosa/attribute_
#    mapping.py) splits the internal_attributes.yaml `saml:` name on `.`
#    (nested-attribute-template syntax) before looking it up -- and a raw OID
#    URI is nothing but dots (`urn:oid:1.3.6.1.4.1.25178.4.1.6`), so the split
#    lookup fails and the attribute is silently dropped a second time, in a
#    completely different layer of the stack.
#
# The correct fix -- and the one a real SATOSA deployment would use for any
# attribute pysaml2 doesn't ship a map for -- is a custom attribute-converter
# map under the SAME NameFormat identifier, so voPersonID arrives in `ava`
# under a dot-free friendly name exactly like the other four attributes
# already do. This file is loaded via `sp_config.attribute_map_dir:
# attributemaps` (SAT-04). Because `list_to_local`'s dict keeps only the LAST
# converter per identifier, this module re-exports every entry from the
# bundled `saml_uri.py` map plus the one voPersonID addition -- dropping this
# file (or renaming it to sort before "saml_uri.py") would silently lose the
# mail/displayName/eduPersonEntitlement/eduPersonScopedAffiliation mappings
# again. The `zz_` filename prefix guarantees this file sorts last in
# `ac_factory()`'s `sorted(os.listdir(path))` load order.
import saml2.attributemaps.saml_uri as _upstream

VOPERSON_OID = "urn:oid:1.3.6.1.4.1.25178.4.1.6"

MAP = {
    "identifier": _upstream.MAP["identifier"],
    "fro": dict(_upstream.MAP["fro"], **{VOPERSON_OID: "voPersonID"}),
    "to": dict(_upstream.MAP["to"], **{"voPersonID": VOPERSON_OID}),
}
