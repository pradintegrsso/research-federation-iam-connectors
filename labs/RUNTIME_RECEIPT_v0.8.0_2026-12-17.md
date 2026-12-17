# Lab runtime receipt for v0.8.0 (2026-12-17)

All seven labs were built from this repository and run end to end with the
versions below, twice, each time from removed containers and volumes. In both runs
every container reported healthy and every `smoke.py --json` returned `ok=true`
with `proof_state=local_runtime_tested`.

Earlier runs the same day found defects that are fixed in these files: the
LimeSurvey and Redmine health checks could never pass, and LAB-06b lost
`eduperson_scoped_affiliation`. The SATOSA tests now check every expected claim for
every persona, not only the groups.

| Lab | Versions that ran | Result |
|---|---|---|
| LAB-01 Keycloak + JupyterHub | Keycloak 26.8.3, JupyterHub 5.5.5, OAuthenticator 17.6.0 | 4 of 4 users as expected, including one without a durable subject that is refused |
| LAB-02 SimpleSAMLphp | SimpleSAMLphp 2.5.6 | 6 of 6 personas |
| LAB-03 Redmine | `redmine:6`, Keycloak 26.8.3, PostgreSQL 16 | login, durable subject and group sync confirmed in the database |
| LAB-04 LimeSurvey | `martialblog/limesurvey:6-apache`, MariaDB 11 | import confirmed in the database, password empty |
| LAB-05 Proxy headers | Python 3.12 test services | spoofed headers removed, missing subject refused |
| LAB-06 SATOSA + SimpleSAMLphp | SATOSA 8.6.0, pysaml2 7.5.5, pyop 3.5.0 | 6 of 6 personas, all expected claims |
| LAB-06b SATOSA + Shibboleth | Shibboleth IdP 5.3.0, Jetty 12.1.16, same SATOSA image | 6 of 6 personas, all expected claims |

What this confirms for the SATOSA guide: `voPersonID` reaches the OIDC claims with
pysaml2's bundled attribute map alone, in both SATOSA labs, without a custom
converter.

Images behind the floating tags on that day (index digests):

- `redmine:6` `sha256:300355c752f3175e3e6d0fcf061802f916be497f2fc7c4e2781bb1e2b734e058`
- `postgres:16` `sha256:a58e0deb74f7f4e9241cabc21dc18b9ba9d1e6d311fe099edbfd52fc8692c811`
- `martialblog/limesurvey:6-apache` `sha256:47a0e31b61b293aea7ded85b6a0e040ea375c8830653c99a8e43da74a87f8221`
- `mariadb:11` `sha256:2b25eed044d8a905fc485627cd479a424b44561ae5f5a39b63cc3e89edbb20d8`
- `php:8.3-apache` `sha256:fbaa7a681182819711b6b1966fd9a080aad83071e8fcd6a440da35ae6833edea`
- `python:3.12-slim` `sha256:5b5fe805d367f8f5a359ded6ab2652b7f9a206453ee6ee789c0045ba6ec15016`
- `eclipse-temurin:17-jdk-jammy` `sha256:163b4478e9f04b27dfa6e0c598fe27727b7bf79b75acd2638cff9d264c258735`

## How it ran

Linux x86_64, rootless Podman 5.7.0 with podman-compose 1.6.0, not Docker. The
compose files, images and `smoke.py` scripts were used unchanged. These things
differed from the README commands:

- A small `docker` wrapper passed the `docker compose exec` calls in two `smoke.py`
  scripts to podman-compose.
- `docker compose up --wait` was not used. A script started the services and polled
  their health status before each test.
- Unqualified image names were set to resolve to `docker.io`, as Docker does.
- That host's DNS does not answer for `localtest.me`, so the test client resolved
  `*.localtest.me` to `127.0.0.1` itself.
- Rootless Podman cannot use port 443. LAB-06b was published on port 10443 with
  `RFIC_SHIB_IDP_HTTPS_PORT`, and the client sent its port 443 connections there.

## Not claimed

Synthetic users on one machine. No production system, real federation, metadata
registration or certification was tested. The versions were not run with Docker
for this receipt; the July 2026 receipts used Docker with the older versions.
