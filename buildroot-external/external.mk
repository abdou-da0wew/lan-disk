# Force NBD TLS; do not accept a plaintext-only build.
NBD_CONF_OPTS += --with-gnutls
NBD_DEPENDENCIES += gnutls
