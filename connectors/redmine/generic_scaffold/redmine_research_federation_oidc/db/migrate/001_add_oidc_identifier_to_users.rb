# frozen_string_literal: true

# Adds the durable federated subject identifier used to link a Redmine account
# to a federation identity across email changes.
class AddOidcIdentifierToUsers < ActiveRecord::Migration[7.2]
  def change
    add_column :users, :oidc_identifier, :string
    add_index :users, :oidc_identifier, unique: true
  end
end
