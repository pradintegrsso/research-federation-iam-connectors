# Baobab LIMS Source Spec Matrix

Status: `SOURCE_BACKED_MATRIX`

Source references:

- Core repo: `https://github.com/BaobabLims/baobab.lims`
- Captured HEAD: `78e27463bf20b22af14ea52de70d39c2f69551cb`
- License observed in repo: GPL-3.0-only

This matrix describes identity and authorization surfaces visible in the public
Baobab LIMS source scan. Baobab is a Plone/Bika-derived biobank LIMS; it is not
a runtime validation claim and not a recommendation to deploy any Baobab
customization.

## Feature Matrix

| ID | Surface | Source File | Security Sensitive | Mutation Surface | Helper Coverage | Boundary |
|---|---|---|---|---|---|---|
| BB-F01 | Custom BAOBAB permission constants | `baobab/lims/permissions.py` | yes | no | COVERED_BY_permission_vocab_table | No fabricated permission names; no implied-permission inference. |
| BB-F02 | Role declaration and permission-to-role grant | `baobab/lims/profiles/default/rolemap.xml` | yes | no | COVERED_BY_role_permission_matrix | Respect `acquire` attribute; EMS-only ShowSharableSamples grant. |
| BB-F03 | Biospecimen sample workflow per-state matrix | `baobab/lims/profiles/default/workflow_csv/bika_sample_workflow.csv` | yes | no | COVERED_BY_workflow_state_role_matrix | State context mandatory; no flattening of per-state grants. |
| BB-F04 | Project workflow permission-role maps | `baobab/lims/profiles/default/workflows/bika_project_workflow/definition.xml` | yes | yes | COVERED_BY_workflow_state_role_matrix | Client cannot modify projects; respect acquired=False. |
| BB-F05 | Kit assembly ManageKits guard | `baobab/lims/profiles/default/workflow_csv/bika_kit_assembly_workflow.csv` | yes | yes | PARTIAL_REVIEW_NOTE | ManageKits not mapped in local rolemap; upstream bika.lims grant needed. |
| BB-F06 | Inventory order Dispatch/Receive/Store guards | `baobab/lims/profiles/default/workflow_csv/bika_inventory_order_workflow.csv` | yes | yes | PARTIAL_REVIEW_NOTE | No local rolemap grant; upstream resolution required. |
| BB-F07 | Shipment ManageShipments / Client Receive guard | `baobab/lims/profiles/default/workflow_csv/bika_shipments_workflow.csv` | yes | yes | COVERED_BY_role_permission_matrix | Client mutation surface in shipment context must be flagged. |
| BB-F08 | EMS ISharableSample content filter | `baobab/lims/browser/biospecimens/biospecimens.py` | yes | no | NOT_COVERED | EMS visibility scoped to ISharableSample, runtime only. |
| BB-F09 | Role-based dashboard redirect on login | `baobab/lims/browser/bika-frontpage.py` | yes | no | NOT_COVERED | No role inference from navigation behavior. |
| BB-F10 | JSON API Unauthorized guard | `baobab/lims/jsonapi/api.py` | yes | yes | NOT_COVERED | Plone-session/basic-auth; runtime Zope security only. |
| BB-F11 | CSRF CheckAuthenticator guard | `baobab/lims/browser/biospecimen/workflow.py` | yes | no | NOT_COVERED | No bypass of authenticator token. |
| BB-F12 | Audit log AuditUser/ItemType security check | `baobab/lims/browser/auditlogs/auditlog.py` | yes | no | NOT_COVERED | AuditLog not editable by non-manager roles; no identity exposure. |
| BB-F13 | Biospecimen ClassSecurityInfo field permissions | `baobab/lims/content/biospecimen.py` | yes | yes | PARTIAL_REVIEW_NOTE | SubjectID not Analyst-writable; method-level restrictions may apply. |
| BB-F14 | Client-scoped project listing path restriction | `baobab/lims/browser/client/projects.py` | yes | no | NOT_COVERED | Path-scoped isolation at view layer, not workflow permission layer. |

## Design Implications

1. Baobab cannot be treated as a login-only connector. Its authorization model
   includes custom BAOBAB permissions, nine declared roles, per-workflow-state
   permission matrices, `acquire`/`acquired=False` scope enforcement, and
   runtime Python content filtering (EMS ISharableSample, Client path scope).
2. A federation entitlement can at most create an access-plan proposal. It does
   not prove effective access in a Baobab instance.
3. Several guard permissions (ManageKits, the inventory order guards) are not
   mapped in the local `rolemap.xml`; they require upstream bika.lims grant
   resolution before any role can be claimed to hold them.
4. The Client role is a mutation surface in the shipment workflow
   (`BAOBAB: Manage Shipments`, acquire=True). This must be flagged, not flattened.
5. EMS visibility and Client tenant isolation are enforced in view-layer Python,
   invisible to rolemap/workflow analysis and not reproducible offline.
6. A small helper is justified only for entitlement-to-lab-role planning and
   scope rejection. Runtime Baobab mutation is deliberately not implemented.

## Non-Claims

- No Baobab instance was contacted.
- No Baobab source was copied into this repository.
- No Plone, PAS, Bika JSON API, OIDC, SAML, LDAP, or live authentication/login
  flow was exercised.
- No biospecimen, sample, subject, storage, kit, inventory, shipment, audit, or
  any lab/clinical/patient data is in scope.
- No claim is made that this lane is a production Baobab connector.
