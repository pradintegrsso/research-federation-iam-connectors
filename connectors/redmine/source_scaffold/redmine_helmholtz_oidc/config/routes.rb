# frozen_string_literal: true

# OmniAuth handles the request phase internally via middleware.
# We only need routes for the callback (GET+POST — IdP may use either)
# and the failure endpoint.
match '/auth/helmholtz_aai/callback',
      to: 'helmholtz_oidc#callback',
      via: %i[get post],
      as: :helmholtz_oidc_callback

get '/auth/failure',
    to: 'helmholtz_oidc#failure',
    as: :helmholtz_oidc_failure
