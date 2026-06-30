# frozen_string_literal: true

# The request phase is a Redmine controller action, not Rack middleware. That
# keeps the plugin compatible with Redmine 6 / Rails 7.2, where the middleware
# stack is frozen before plugins finish loading. Login initiation remains
# POST-only so it does not reopen the login-CSRF class.
post '/auth/research_federation',
     to: 'research_federation_oidc#login',
     as: :research_federation_oidc_login

# The callback accepts GET and POST because identity providers may use either
# response mode.
match '/auth/research_federation/callback',
      to: 'research_federation_oidc#callback',
      via: %i[get post],
      as: :research_federation_oidc_callback

get '/auth/failure',
    to: 'research_federation_oidc#failure',
    as: :research_federation_oidc_failure
