# frozen_string_literal: true

# The OmniAuth request phase is served by the middleware, so only the callback
# and failure endpoints are routed here. The callback accepts GET and POST
# because the identity provider may use either response mode.
match '/auth/research_federation/callback',
      to: 'research_federation_oidc#callback',
      via: %i[get post],
      as: :research_federation_oidc_callback

get '/auth/failure',
    to: 'research_federation_oidc#failure',
    as: :research_federation_oidc_failure
