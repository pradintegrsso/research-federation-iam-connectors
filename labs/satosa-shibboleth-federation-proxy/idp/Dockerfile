# SPDX-License-Identifier: Apache-2.0
# Copyright 2026 Pradeep Thiyagarajan
#
# RFIC-LAB-06b Shibboleth Identity Provider 5.x (SHIB-01). Built from the
# pinned official shibboleth.net distribution tarball (reproducible, same
# pattern as RFIC-LAB-02's pinned SimpleSAMLphp tarball) plus a pinned
# official Eclipse Jetty 12.1.x jetty-home (Maven Central), running under the
# Jetty "ee11" environment -- confirmed as the required environment for IdP
# 5.2.3 by extracting and reading the official JettyBasePlugin's own shipped
# webapps/idp.xml (org.eclipse.jetty.ee11.webapp.WebAppContext) and
# shibboleth.mod (ee11-annotations/ee11-deploy/ee11-jsp/ee11-jstl/ee11-plus/
# ee11-servlets/ee11-webapp) from jetty-base-plugin-dist-1.0.1.tar.gz.
#
# Jetty runs BOTH a plain HTTP connector (8080, internal-only -- SATOSA's
# metadata fetch) and an HTTPS connector (8443, mapped to host 443). This was
# NOT the original plan: this lab first tried plain HTTP only, matching
# RFIC-LAB-02's SimpleSAMLphp posture, but install.sh's own metadata generator
# hardcodes every SAML2 endpoint Location (SSO, SLO, ...) to
# "https://<idp.host.name>" with NO port at all, regardless of the literal
# scheme/port given in idp.entityID (empirically confirmed: an explicit
# https://...:8445 entityID still produced a bare, portless https Location).
# An absent port means "default port for the scheme" per URL syntax, so the
# browser-mediated SSO redirect (dialed by smoke.py, exactly as a real browser
# would) can only be reached if this IdP is actually listening on 443. Hence
# the self-signed keystore generated at container start below and the host
# port mapping to 443 in docker-compose.yml.
#
# The IdP itself is installed at CONTAINER START, not at build time
# (entrypoint.sh) -- signing/encryption/sealer keys are generated fresh every
# run and are never committed, matching the "generated at container start
# only" posture already established for every prior RFIC lab (SATOSA,
# SimpleSAMLphp). Only the Jetty runtime (modules, webapp context descriptor)
# and this lab's own JAAS module + conf overlay are baked into the image --
# none of that is secret material.
FROM eclipse-temurin:17-jdk-jammy

ARG IDP_VERSION=5.3.0
ARG IDP_SHA256=ab24334cddbd155f72af1ec8d5285f9cdcf092da4228c46504a585759dea1468
ARG JETTY_VERSION=12.1.16
ARG JETTY_SHA256=e45d92f3fde69e9f049641c5d2684a780bfdbc7f6782802b425d12c1a3e16037

# Nashorn JS engine (T1 source: Maven Central) + its ASM runtime deps.
# Empirically required (2026-07-01): JDK 15+ removed the built-in Nashorn
# engine; Shibboleth ships this as an optional "nashorn" plugin
# (net.shibboleth.idp.plugin.nashorn), but that plugin's own installer
# (bin/plugin.sh) requires interactive PGP-key-trust confirmation even under
# --noPrompt ("Key import barred by user"), so this Dockerfile fetches the
# same underlying JSR-223 engine directly from Maven Central instead --
# nashorn-core registers its own javax.script.ScriptEngineFactory via
# META-INF/services, so dropping these jars into edit-webapp/WEB-INF/lib
# (see entrypoint.sh) is sufficient; no Shibboleth-plugin machinery needed.
ARG NASHORN_VERSION=15.7
ARG NASHORN_SHA256=3f2b62e55b5458ba2e8a0cc4599aa3abe81b1422e31c38bb8294a7096ceee6f2
ARG ASM_VERSION=7.3.1
ARG ASM_SHA256=2f67e11ceec819ebd88ddee5300aba699b1cbab2e20c22e97cf027d3be93959b
ARG ASM_COMMONS_SHA256=87cd8bb3c6bf6bcbb33fca48060c5065f66ebf6a3d7de9bf18bff51bcf156ebc
ARG ASM_TREE_SHA256=f91a4a8aa868c5c4665bb4fd134019a91f9f8b9216527fba295e3c8b5422b78b
ARG ASM_UTIL_SHA256=182128592742ed4883ac82bf205f137b6bfbe1234c68e6feb13759e75a85b729

RUN apt-get update \
    && apt-get install -y --no-install-recommends curl ca-certificates \
    && apt-get clean \
    && rm -rf /var/lib/apt/lists/*

# ---------------------------------------------------------------------------
# Pinned official Shibboleth IdP distribution (SHIB-01). Source only -- the
# actual /opt/shibboleth-idp instance is created fresh by entrypoint.sh.
# Uses the /archive/ path on purpose: shibboleth.net removes a superseded
# version from the top-level path, which breaks a pinned build later.
# ---------------------------------------------------------------------------
RUN curl -fsSL -o /tmp/idp.tar.gz \
        "https://shibboleth.net/downloads/identity-provider/archive/${IDP_VERSION}/shibboleth-identity-provider-${IDP_VERSION}.tar.gz" \
    && echo "${IDP_SHA256}  /tmp/idp.tar.gz" | sha256sum -c - \
    && mkdir -p /opt/idp-src \
    && tar -xzf /tmp/idp.tar.gz -C /opt/idp-src --strip-components=1 \
    && rm /tmp/idp.tar.gz

# ---------------------------------------------------------------------------
# Pinned official Eclipse Jetty jetty-home (T1 source: Maven Central).
# ---------------------------------------------------------------------------
RUN curl -fsSL -o /tmp/jetty-home.tar.gz \
        "https://repo1.maven.org/maven2/org/eclipse/jetty/jetty-home/${JETTY_VERSION}/jetty-home-${JETTY_VERSION}.tar.gz" \
    && echo "${JETTY_SHA256}  /tmp/jetty-home.tar.gz" | sha256sum -c - \
    && mkdir -p /opt/jetty-home \
    && tar -xzf /tmp/jetty-home.tar.gz -C /opt/jetty-home --strip-components=1 \
    && rm /tmp/jetty-home.tar.gz

# jetty-base: HTTP + HTTPS/SSL, ee11 (Servlet 6.1, matching IdP 5.x's own
# requirement), deploy/webapp/jsp/jstl/annotations/plus/servlets so idp.war
# (a standard servlet + JSP + JSTL webapp) can be deployed. --approve-all-
# licenses avoids an interactive prompt for the JSP/JSTL modules' bundled
# third-party jars.
RUN mkdir -p /opt/jetty-base \
    && cd /opt/jetty-base \
    && java -jar /opt/jetty-home/start.jar --approve-all-licenses \
        --add-modules=resources,server,ext,http,ssl,https,ee11-deploy,ee11-webapp,ee11-annotations,ee11-jsp,ee11-jstl,ee11-plus,ee11-servlets

# Overrides the auto-generated start.d/http.ini and start.d/ssl-context.ini
# (created by --add-modules=http,ssl above, confirmed by extracting
# modules/http.mod and modules/ssl-context.mod from this exact jetty-home
# tarball) to bind 0.0.0.0 and to point at the keystore entrypoint.sh
# generates fresh at container start (etc/keystore.p12 relative to
# $JETTY_BASE is ssl-context.mod's own default path). The keystore password
# is a fixed, synthetic, non-secret constant -- baked into this ini at build
# time is fine because the keystore file itself is regenerated every run.
COPY jetty-base-overlay/http.ini /opt/jetty-base/start.d/http.ini
COPY jetty-base-overlay/ssl-context.ini /opt/jetty-base/start.d/ssl-context.ini
COPY jetty-base-overlay/ssl.ini /opt/jetty-base/start.d/ssl.ini
COPY jetty-base-overlay/idp-context.xml /opt/jetty-base/webapps/idp.xml

# ---------------------------------------------------------------------------
# Custom JAAS LoginModule (RFIC-LAB-06b, zero external dependencies -- only
# javax.security.auth.* from the JDK). Compiled at build time (pure code, no
# secrets); staged into edit-webapp/WEB-INF/lib by entrypoint.sh after
# install.sh creates a fresh edit-webapp/ skeleton, then bin/build.sh picks it
# up into idp.war.
# ---------------------------------------------------------------------------
COPY jaas/RficPersonaLoginModule.java /tmp/jaas-src/RficPersonaLoginModule.java
RUN mkdir -p /tmp/jaas-classes \
    && javac -d /tmp/jaas-classes /tmp/jaas-src/RficPersonaLoginModule.java \
    && jar cf /opt/rfic-lab06b-jaas.jar -C /tmp/jaas-classes . \
    && rm -rf /tmp/jaas-src /tmp/jaas-classes

# ---------------------------------------------------------------------------
# Nashorn + ASM jars, staged for entrypoint.sh alongside the JAAS jar.
# ---------------------------------------------------------------------------
RUN mkdir -p /opt/rfic-lab06b-webapp-libs \
    && curl -fsSL -o /opt/rfic-lab06b-webapp-libs/nashorn-core.jar \
        "https://repo1.maven.org/maven2/org/openjdk/nashorn/nashorn-core/${NASHORN_VERSION}/nashorn-core-${NASHORN_VERSION}.jar" \
    && echo "${NASHORN_SHA256}  /opt/rfic-lab06b-webapp-libs/nashorn-core.jar" | sha256sum -c - \
    && curl -fsSL -o /opt/rfic-lab06b-webapp-libs/asm.jar \
        "https://repo1.maven.org/maven2/org/ow2/asm/asm/${ASM_VERSION}/asm-${ASM_VERSION}.jar" \
    && echo "${ASM_SHA256}  /opt/rfic-lab06b-webapp-libs/asm.jar" | sha256sum -c - \
    && curl -fsSL -o /opt/rfic-lab06b-webapp-libs/asm-commons.jar \
        "https://repo1.maven.org/maven2/org/ow2/asm/asm-commons/${ASM_VERSION}/asm-commons-${ASM_VERSION}.jar" \
    && echo "${ASM_COMMONS_SHA256}  /opt/rfic-lab06b-webapp-libs/asm-commons.jar" | sha256sum -c - \
    && curl -fsSL -o /opt/rfic-lab06b-webapp-libs/asm-tree.jar \
        "https://repo1.maven.org/maven2/org/ow2/asm/asm-tree/${ASM_VERSION}/asm-tree-${ASM_VERSION}.jar" \
    && echo "${ASM_TREE_SHA256}  /opt/rfic-lab06b-webapp-libs/asm-tree.jar" | sha256sum -c - \
    && curl -fsSL -o /opt/rfic-lab06b-webapp-libs/asm-util.jar \
        "https://repo1.maven.org/maven2/org/ow2/asm/asm-util/${ASM_VERSION}/asm-util-${ASM_VERSION}.jar" \
    && echo "${ASM_UTIL_SHA256}  /opt/rfic-lab06b-webapp-libs/asm-util.jar" | sha256sum -c -

# Conf overlay applied on top of the fresh install.sh-generated conf/ at
# container start (see entrypoint.sh) -- these are the actual RFIC-LAB-06b
# proof-surface files (attribute-resolver.xml, attribute-filter.xml,
# metadata-providers.xml, relying-party.xml, the custom voPersonID registry
# entry, the password-authn-config.xml validator swap, and jaas.config).
COPY conf-overlay/ /opt/rfic-conf-overlay/

COPY entrypoint.sh /usr/local/bin/rfic-entrypoint.sh
RUN chmod +x /usr/local/bin/rfic-entrypoint.sh

ENV JETTY_HOME=/opt/jetty-home
ENV JETTY_BASE=/opt/jetty-base
ENV IDP_HOME=/opt/shibboleth-idp

ENTRYPOINT ["/usr/local/bin/rfic-entrypoint.sh"]
