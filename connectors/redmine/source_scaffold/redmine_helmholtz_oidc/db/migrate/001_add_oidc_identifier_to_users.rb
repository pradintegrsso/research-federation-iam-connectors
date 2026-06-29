# frozen_string_literal: true

class AddOidcIdentifierToUsers < ActiveRecord::Migration[7.2]
  def change
    add_column :users, :oidc_identifier, :string
    add_index :users, :oidc_identifier, unique: true
  end
end
