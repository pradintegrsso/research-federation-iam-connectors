# iSkyLIMS Source Spec Matrix

Status: `SOURCE_BACKED_MATRIX`

Source references:

- Core repo: `https://github.com/BU-ISCIII/iskylims`
- Captured HEAD: `51dd187273a9180adae64a10b5c251795141c7d0`
- License observed in repo: GPL-3.0-only

This matrix describes identity and authorization surfaces visible in the public
iSkyLIMS source scan. It is not a runtime validation claim and not a
recommendation to deploy any iSkyLIMS customization.

## Feature Matrix

| ID | Surface | Source Evidence | Behavior Signal | Helper Coverage | Boundary |
|---|---|---|---|---|---|
| IS-F01 | has_group template filter | `django_utils/templatetags/user_groups.py` | Template-layer authorization checks whether the authenticated user belongs to a named Django Group, used to conditionally render UI elements. | Covered by group-membership check. | Helper does not resolve live Group membership or enumerate group members. |
| IS-F02 | WetlabManager group gate in wetlab views | `wetlab/views.py` | Multiple wetlab views enforce WetlabManager group membership before granting run and sequencing management functions. | Covered by wetlab group gate. | Helper does not assess a live user against this gate or read membership records. |
| IS-F03 | WetlabManager group name constant | `wetlab/config.py` | `WETLAB_MANAGER = "WetlabManager"` names the privileged wetlab Django Group referenced by view-layer gates. | Covered by role vocabulary. | Helper does not suggest alternative names or infer permissions beyond the constant. |
| IS-F04 | ServiceManager group gate in drylab views | `drylab/views.py` | Multiple drylab views enforce ServiceManager group membership before service, pipeline, and resolution management. | Covered by drylab group gate. | Helper does not resolve live service/resolution data or enumerate members. |
| IS-F05 | ServiceManager group name constant | `drylab/config.py` | `SERVICE_MANAGER = "ServiceManager"` names the privileged bioinformatics-service Django Group. | Covered by role vocabulary. | Helper does not infer entitlements beyond named-group membership. |
| IS-F06 | Seed fixture for Django Group records | `conf/first_install_tables.json` | Bootstraps the two named groups with empty permission lists; access control is purely group-name-based at install. | Covered by role vocabulary. | Helper does not modify the fixture or claim additional seeded groups. |
| IS-F07 | Profile model center/position fields | `django_utils/models.py` | Extends the User model with center, position, area; center scopes which runs a user may see via sharing groups. | Partial review note; center scoping is contextual, not a hard gate. | Helper does not read live center or profile field values. |
| IS-F08 | Admin User + ProfileInline registration | `django_utils/admin.py` | Overrides UserAdmin to inline Profile editing, exposing group membership, is_staff, is_superuser, and center/position through `/admin/`. | Covered by admin IAM surface. | Helper does not suggest admin record changes or enumerate admin-visible users. |
| IS-F09 | @login_required across all app views | `drylab/views.py` | Every functional view in drylab, wetlab, clinic, and core (except index/contact/thanks) requires an authenticated session. | Covered by login-required gate. | Helper does not bypass or simulate the login redirect. |
| IS-F10 | check_user_group + user_edit sharing-group mutation | `django_utils/views.py` | Reusable group-membership check; user_edit creates/deletes per-user sharing groups governing shared-data visibility. | Covered by group-membership check. | Helper does not enumerate group members or read/modify sharing groups. |
| IS-F11 | Hardcoded `username == 'admin'` gate | `core/views.py` | The user_login view listing all users with last-login is restricted to the literal username `admin`, not a group/permission check. | Partial review note; non-standard IAM pattern worth flagging. | Helper does not expose the user list or last-login data. |
| IS-F12 | REST API auth (Session + Basic + IsAuthenticated) | `wetlab/api/views.py` | DRF endpoints require authentication but apply no WetlabManager/ServiceManager group gate at the API layer. | Partial review note; API layer lacks the view-layer group gate. | Helper does not read API payloads or attempt live API calls. |
| IS-F13 | ALLOWED_EMAIL_DOMAINS registration restriction | `conf/template_settings.txt` | Self-registration is restricted to configured email domains, enforced in user_creation and user_edit. | Covered by registration domain gate. | Helper does not enumerate valid addresses or suggest bypass. |
| IS-F14 | User self-registration view (no admin approval) | `django_utils/views.py` | Any visitor may submit user_creation to create an account if the email domain passes; no admin approval workflow in source. | Covered by user-registration surface. | Helper does not create/simulate accounts or bypass domain validation. |

## Design Implications

1. iSkyLIMS authorization is group-name-based: access is decided by membership
   in the `WetlabManager` and `ServiceManager` Django Groups, not by Django
   model-level permissions (the install fixture seeds both groups with empty
   permission lists).
2. A federation entitlement can at most create an access-plan proposal. It does
   not prove effective access, because Django group membership, per-user
   sharing groups, center scoping, and view-layer gates still need
   instance-side evidence.
3. The hardcoded `username == 'admin'` gate and the API-layer absence of the
   group gate are governance-relevant observations, not behaviors the helper
   reproduces.
4. Self-registration plus an email-domain allowlist is the account-creation
   boundary; this helper documents it but never exercises it.
5. A small helper is justified only for entitlement-to-group/role planning and
   scope rejection. Runtime iSkyLIMS mutation is deliberately not implemented.

## Non-Claims

- No iSkyLIMS instance was contacted.
- No iSkyLIMS source was copied into this repository.
- No Django, DRF, REST API, OIDC, SAML, LDAP, or live authentication/login flow
  was exercised.
- No sample, library-prep, sequencing-run, project, resolution, result, or
  patient/clinical data is in scope.
- No claim is made that this lane is a production iSkyLIMS connector.
