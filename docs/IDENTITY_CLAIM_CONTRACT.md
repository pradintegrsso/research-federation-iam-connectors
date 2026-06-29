# Identity Claim Contract

This repo treats federated identity claims as an application-integration
contract, not as UI decoration.

## Durable Subject Key

Preferred subject order:

1. `voperson_id`
2. `sub` only when the target federation does not release `voperson_id`

Rationale:

- Email can be reassigned.
- `eduPersonPrincipalName` can vary across identity providers.
- A federation-issued persistent identifier is safer for account linking.

Absence of all configured subject claims is a hard failure for automatic
provisioning.

## Entitlements

The common parser accepts both:

- `entitlements`
- `eduperson_entitlement`

Default recognized group entitlement shape:

```text
urn:geant:helmholtz.de:group:<GROUP>[:<SUBGROUP>][:role=<ROLE>]#<AUTHORITY>
```

The parser is Helmholtz-first by default because this repository starts from
that implementation context. Other GÉANT/AARC-G069 namespaces must be supplied
explicitly through `entitlement_namespace`.

Non-matching entitlement URNs are ignored by the group parser. They may be useful
for other authorization flows, but they must not accidentally become application
groups.

## Absence Is Not Always Failure

| Claim | Empty/absent handling |
|---|---|
| `voperson_id` / durable subject | fail closed |
| `entitlements` | valid empty list |
| `eduperson_scoped_affiliation` | default to `affiliate@login.helmholtz.de`; override or disable for non-Helmholtz contexts |
| `email` | keep nullable; connector decides whether target app requires it |
