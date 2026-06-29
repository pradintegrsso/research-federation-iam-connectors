# SENAITE Source Spec Matrix

Status: `SOURCE_BACKED_MATRIX`

Source references:

- Core repo: `https://github.com/senaite/senaite.core`
- Captured HEAD: `039c7e7cfa01d08817bdd48684ebc9c01989b334`
- License observed in repo: GPL-2.0

This matrix describes identity and authorization surfaces visible in the public
SENAITE source scan. It is not a runtime validation claim and not a
recommendation to deploy any SENAITE customization.

## Feature Matrix

| ID | Surface | Source Evidence | Behavior Signal | Helper Coverage | Boundary |
|---|---|---|---|---|---|
| SN-F01 | Authentication substrate | `buildout.base.cfg`, Plone user configuration, Plone membership APIs in source | SENAITE runs on Plone; authentication is substrate-dependent rather than a standalone federation connector in this scan. | Not covered. | No OIDC/SAML/LDAP runtime claim. |
| SN-F02 | Lab role vocabulary | `src/senaite/core/permissions/localroles.py` | Lab roles include Analyst, Lab Clerk, Preserver, Publisher, Sampler, Verifier, Lab Manager, Manager. | Covered by `SENAITE_LAB_ROLES`. | Manager is privileged and not auto-assigned by default. |
| SN-F03 | Hidden/base role boundary | `src/senaite/core/config/roles.py` | Roles such as Client, ClientGuest, Owner, Reader, Reviewer, Site Administrator are treated as hidden/base roles. | Partially covered as review notes. | Helper does not assign hidden/base Plone roles. |
| SN-F04 | Dynamic local roles | `src/senaite/core/adapters/localroles.py`, `IDynamicLocalRoles` | Local roles can be computed dynamically per principal and context. | Not mutated; called out in plan notes. | Federation entitlement mapping cannot prove effective local roles. |
| SN-F05 | Client/contact linkage | `IClientAwareMixin`, client catalog fields, linked-client change history | Client-bound content and contact-user linkage affect visibility. | Covered only as explicit `client_uid` rule metadata. | No client/contact creation or lookup. |
| SN-F06 | JSON API permission gate | `src/senaite/core/tests/test_jsonapi_security.py`, `check_jsonapi_permission` | State-changing routes and user enumeration must enforce `AccessJSONAPI`. | Not covered. | Helper does not call JSON API. |
| SN-F07 | User enumeration route | `src/bika/lims/jsonapi/getusers.py` | `@@API/getusers` can return users for requested roles when permission gate passes. | Not covered. | No user enumeration. |
| SN-F08 | Catalog read API | `src/bika/lims/jsonapi/read.py` | `@@API/read` can return catalog objects and include fields/methods. | Not covered. | No catalog or lab-object reads. |
| SN-F09 | Workflow / transition permissions | `src/bika/lims/permissions.py`, permission constants | Workflow and transition permissions exist for sample, analysis, result, publish, verify, and related actions. | Not covered. | No workflow mutation or result access. |
| SN-F10 | Linked client-user evolution | `CHANGES.rst` entries `#2940`, `#2934`, `#2938`, `#2939`, `#2945` | Recent changes emphasize linked users, dynamic local roles, client role handling, and removal of legacy per-client groups. | Reflected in notes only. | Current source behavior must be reviewed before runtime connector extraction. |
| SN-F11 | Client sharing local role | `ClientShareableLocalRoles` | Shared client content can grant `ClientGuest` local role when contact linkage matches. | Not covered. | Effective access cannot be inferred from global role alone. |
| SN-F12 | Lab data exclusion | Repository purpose + SENAITE domain model | LIMS contains sample, analysis, instrument, result, and client data. | Covered by `assert_no_lab_data_fields`. | Lab data and results are out of scope for this public helper. |

## Design Implications

1. SENAITE cannot be treated as a login-only connector. Its authorization model
   includes lab roles, hidden/base roles, local roles, dynamic local roles,
   client/contact linkage, workflow permissions, and API permission gates.
2. A federation entitlement can at most create an access-plan proposal. It does
   not prove effective access in a SENAITE instance.
3. Client/contact linkage is operationally important, but it is not safe to
   model as generic group sync without source-specific review.
4. JSON API and workflow surfaces are governance-relevant, but this repo should
   keep them as source-mapped documentation until a live sandbox exists.
5. A small helper is justified only for entitlement-to-lab-role planning and
   scope rejection. Runtime SENAITE mutation is deliberately not implemented.

## Non-Claims

- No SENAITE instance was contacted.
- No SENAITE source was copied into this repository.
- No Plone, PAS, JSON API, OIDC, SAML, LDAP, or live authentication flow was
  exercised.
- No sample, instrument, biospecimen, patient, result, or report data is in
  scope.
- No claim is made that this lane is a production SENAITE connector.
