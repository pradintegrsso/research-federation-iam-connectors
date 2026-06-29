# OpenELIS-Global Source Spec Matrix

Status: `SOURCE_BACKED_MATRIX`

Source references:

- Core repo: `https://github.com/DIGI-UW/OpenELIS-Global-2`
- Captured HEAD: `8af0bf8fcbda18baff0ed651ce80216fa64834a5`
- License observed in repo: MPL-2.0 (`LICENSE.md`)

This matrix describes identity and authorization surfaces visible in the public
OpenELIS-Global-2 source scan. It is not a runtime validation claim and not a
recommendation to deploy any OpenELIS customization.

## Feature Matrix

| ID | Surface | Source Evidence | Behavior Signal | Helper Coverage | Boundary |
|---|---|---|---|---|---|
| OE-F01 | Spring Security filter chain declaration | `src/main/java/org/openelisglobal/security/SecurityConfig.java` | @EnableWebSecurity + @EnableMethodSecurity(prePostEnabled=true) activate global @PreAuthorize/@PostAuthorize. | Covered by role mapping. | No runtime HttpSecurity DSL evaluation or filter-chain match decision. |
| OE-F02 | Open-page / login-page URL allowlists | `src/main/java/org/openelisglobal/security/SecurityConfig.java` | OPEN_PAGES patterns are auth-exempt; `/rest/**` is NOT exempt and needs Basic/form auth. | Partial review note. | No public-access claim from naming alone. |
| OE-F03 | Custom UserDetailsService | `src/main/java/org/openelisglobal/security/login/CustomUserDetailsService.java` | Loads LoginUser, derives GrantedAuthority from role names, checks disabled/locked/passwordExpired at auth time. | Covered by user-lifecycle mapping. | No live account-state returned. |
| OE-F04 | Role authority normalization | `src/main/java/org/openelisglobal/security/login/CustomUserDetailsService.java` | toRoleAuthority()/addAuthoritiesForRole() derive ROLE_* strings; Global Administrator also gets ROLE_ADMIN. | Covered by role mapping. | ROLE_ADMIN only for exactly 'Global Administrator'. |
| OE-F05 | SAML2 / Keycloak SSO filter chain | `src/main/java/org/openelisglobal/security/SecurityConfig.java` | KeycloakAuthoritiesExtractor parses 'oeg-' prefixed Role attributes into the same ROLE_* strings as form login. | Partial review note. | No live SAML assertion or IdP metadata parsing. |
| OE-F06 | OAuth2 / OIDC login filter chain | `src/main/java/org/openelisglobal/security/SecurityConfig.java` | Conditional OIDC chain on org.itech.login.oauth=true; ClientRegistrations.fromOidcIssuerLocation(). | Not covered. | No clientSecret, issuer URL, or token response exposure. |
| OE-F07 | X.509 client-certificate filter chain | `src/main/java/org/openelisglobal/security/SecurityConfig.java` | Optional cert-auth chain extracts CN as username via subjectPrincipalRegex; routes through UserDetailsService. | Not covered. | No cert store, private key, or TLS session reads. |
| OE-F08 | HTTP Basic Auth filter chain (REST / analyzer bridge) | `src/main/java/org/openelisglobal/security/SecurityConfig.java` | @Order(1) BasicAuthRequestedMatcher chain populates UserSessionData and permitted-pages from role-module table. | Covered by API surface mapping. | No Basic auth credential extraction or storage. |
| OE-F09 | BCrypt password hashing and generation | `src/main/java/org/openelisglobal/security/PasswordUtil.java` | BCrypt work factor 12; SecureRandom generation over ALPHA+NUMERIC+SPECIAL of length 12. | Not covered. | No plaintext, hash value, or hash regeneration returned. |
| OE-F10 | Login failure handler | `src/main/java/org/openelisglobal/security/login/CustomAuthenticationFailureHandler.java` | UsernameNotFound and BadCredentials share a generic message to block enumeration; Disabled/Locked/CredentialsExpired have specific codes. | Partial review note. | No username-existence inference or account-status disclosure. |
| OE-F11 | PermissionModule per-role CRUD flags | `src/main/java/org/openelisglobal/systemusermodule/valueholder/PermissionModule.java` | hasSelect/hasAdd/hasUpdate/hasDelete stored per role (system_role_module), loaded at login for permitted-pages; separate from ROLE_*. | Covered by permission-module mapping: `OpenElisPermissionModulePlan` + `propose_permission_module` attach a per-(role, module) CRUD-flag PROPOSAL to a matched role's access plan. | No live permitted-pages set returned; the proposal is not effective access (system_role_module is a runtime DB read). |
| OE-F12 | XSS input-validation filter | `src/main/java/org/openelisglobal/security/SecurityFilter.java` | POST/Update/Save scanned for `<script>`; suspected attacks logged and redirected, not hard-rejected. | Not covered. | No bypass or adequacy comment; runtime scanning out of IAM scope. |
| OE-F13 | Default admin user bootstrap | `src/main/java/org/openelisglobal/config/CreateAdminUserTask.java` | @PostConstruct seeds 'admin' if none exists; password read from adminPassword.txt; isAdmin=YES. | Covered by admin-bootstrap surface. | No adminPassword.txt content read or credential suggestion. |
| OE-F14 | IAuthorizationActionConstants | `src/main/java/org/openelisglobal/common/security/IAuthorizationActionConstants.java` | read/update/edit/create/copy/delete/updateTestComponentTestResult constants govern module actions alongside PermissionModule flags. | Covered by action-constant mapping: `OPENELIS_ACTION_CONSTANTS` vocabulary plus `resolve_action_constants` / `flag_for_action_constant` crosswalk the constants onto the OE-F11 CRUD flags. | No runtime authorization inference from constants alone; mapping is static vocabulary, not a permit decision. |

## Design Implications

1. OpenELIS cannot be treated as a login-only connector. Its authorization
   model spans multiple Spring-Security filter chains (form, SAML2, OIDC,
   X.509, Basic), ROLE_* authority normalization, and a separate per-role
   system_role_module CRUD-flag permission table.
2. A federation entitlement can at most create an access-plan proposal. It does
   not prove effective access in an OpenELIS instance.
3. Privileged roles (Global Administrator, User Account Administrator, the
   ROLE_ADMIN alias) are administrative and are not auto-assigned by default.
4. Multiple authentication paths (OIDC, SAML, X.509) and the default admin
   bootstrap are governance-relevant, but this repo keeps them as source-mapped
   documentation until a live sandbox exists.
5. A small helper is justified only for entitlement-to-role planning and scope
   rejection. Runtime OpenELIS mutation is deliberately not implemented.

## Non-Claims

- No OpenELIS instance was contacted.
- No OpenELIS source was copied into this repository.
- No runtime, OIDC, SAML, X.509, or login flow was exercised.
- No sample, specimen, analysis, patient, result, or report data is in scope.
- No claim is made that this lane is a production OpenELIS connector.
