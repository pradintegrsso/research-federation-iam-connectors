// SPDX-License-Identifier: Apache-2.0
// Copyright 2026 Pradeep Thiyagarajan
//
// RFIC-LAB-06b custom JAAS LoginModule (SHIB-01). Authenticates the six
// synthetic RFIC-LAB-02 personas (reused unchanged) against a hardcoded
// in-memory map -- no LDAP, no Kerberos, no external credential store. This
// is the Shibboleth-IdP-side equivalent of RFIC-LAB-02's authsources.php:
// one file, one synthetic user table, no production target.
//
// This module ONLY authenticates and establishes the Principal name (the
// username). Per-persona attribute release (voPersonID, entitlement, etc.) is
// NOT carried by this module -- it lives entirely in attribute-resolver.xml's
// Script DataConnector, which reads the resolved "uid" (PrincipalName)
// AttributeDefinition and branches on it. Keeping authentication and
// attribute assignment in separate, single-purpose layers mirrors how a real
// deployment would split a credential validator from an attribute source.
//
// Loaded via conf/authn/jaas.config (ShibUserPassAuth application name),
// wired through idp.authn.JAAS.loginConfigNames / idp.authn.JAAS.loginConfig
// in conf/authn/authn.properties, and shibboleth.JAASValidator in
// conf/authn/password-authn-config.xml. Compiled with zero external
// dependencies (only javax.security.auth.* from the JDK itself) and staged
// into edit-webapp/WEB-INF/lib before running the official install.sh, so it
// ends up inside idp.war's own WEB-INF/lib -- the officially-supported
// extension point install.sh's own build step documents ("Overlay from
// edit-webapp to webapp.tmp").
package net.rficlab.lab06b;

import java.io.IOException;
import java.security.Principal;
import java.util.Arrays;
import java.util.HashMap;
import java.util.Map;

import javax.security.auth.Subject;
import javax.security.auth.callback.Callback;
import javax.security.auth.callback.CallbackHandler;
import javax.security.auth.callback.NameCallback;
import javax.security.auth.callback.PasswordCallback;
import javax.security.auth.callback.UnsupportedCallbackException;
import javax.security.auth.login.FailedLoginException;
import javax.security.auth.login.LoginException;
import javax.security.auth.spi.LoginModule;

public final class RficPersonaLoginModule implements LoginModule {

    // Synthetic, non-secret. Lab is disposable; this is not a credential.
    // Matches RFIC-LAB-02's own convention (authsources.php) exactly.
    private static final char[] LAB_PASSWORD = "change-me-local-only".toCharArray();

    private static final Map<String, char[]> PERSONAS = new HashMap<>();
    static {
        PERSONAS.put("alice-researcher", LAB_PASSWORD);
        PERSONAS.put("bob-admin", LAB_PASSWORD);
        PERSONAS.put("carol-no-entitlement", LAB_PASSWORD);
        PERSONAS.put("dave-missing-id", LAB_PASSWORD);
        PERSONAS.put("erin-resource", LAB_PASSWORD);
        PERSONAS.put("frank-unknown", LAB_PASSWORD);
    }

    private Subject subject;
    private CallbackHandler callbackHandler;
    private String username;
    private boolean succeeded;
    private Principal userPrincipal;

    @Override
    public void initialize(final Subject subj, final CallbackHandler handler,
            final Map<String, ?> sharedState, final Map<String, ?> options) {
        this.subject = subj;
        this.callbackHandler = handler;
    }

    @Override
    public boolean login() throws LoginException {
        if (callbackHandler == null) {
            throw new LoginException("RficPersonaLoginModule: no CallbackHandler available");
        }

        final NameCallback nameCallback = new NameCallback("username");
        final PasswordCallback passwordCallback = new PasswordCallback("password", false);
        try {
            callbackHandler.handle(new Callback[] {nameCallback, passwordCallback});
        } catch (final IOException | UnsupportedCallbackException e) {
            throw new LoginException("RficPersonaLoginModule: callback handling failed: " + e.getMessage());
        }

        username = nameCallback.getName();
        final char[] provided = passwordCallback.getPassword();
        passwordCallback.clearPassword();

        final char[] expected = username != null ? PERSONAS.get(username) : null;
        if (expected == null) {
            succeeded = false;
            throw new FailedLoginException("unknown username");
        }
        if (provided == null || !Arrays.equals(provided, expected)) {
            succeeded = false;
            throw new FailedLoginException("invalid password");
        }

        succeeded = true;
        return true;
    }

    @Override
    public boolean commit() throws LoginException {
        if (!succeeded) {
            return false;
        }
        userPrincipal = new RficPersonaPrincipal(username);
        if (!subject.getPrincipals().contains(userPrincipal)) {
            subject.getPrincipals().add(userPrincipal);
        }
        return true;
    }

    @Override
    public boolean abort() throws LoginException {
        final boolean wasSucceeded = succeeded;
        succeeded = false;
        username = null;
        userPrincipal = null;
        return wasSucceeded;
    }

    @Override
    public boolean logout() throws LoginException {
        if (userPrincipal != null) {
            subject.getPrincipals().remove(userPrincipal);
        }
        succeeded = false;
        username = null;
        userPrincipal = null;
        return true;
    }

    /** Minimal java.security.Principal so this module has zero external dependencies. */
    private static final class RficPersonaPrincipal implements Principal {
        private final String name;

        RficPersonaPrincipal(final String principalName) {
            this.name = principalName;
        }

        @Override
        public String getName() {
            return name;
        }

        @Override
        public String toString() {
            return "RficPersonaPrincipal(" + name + ")";
        }

        @Override
        public boolean equals(final Object other) {
            return other instanceof RficPersonaPrincipal && name.equals(((RficPersonaPrincipal) other).name);
        }

        @Override
        public int hashCode() {
            return name.hashCode();
        }
    }
}
