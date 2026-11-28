#!/bin/sh
# Runs at container start (nginx /docker-entrypoint.d/). Enables HTTP basic auth for the whole site
# when BASIC_AUTH_USER and BASIC_AUTH_PASSWORD are set. Setting only one of them is treated as a
# misconfiguration and the container refuses to start: never silently public.
set -eu

AUTH_CONF=/etc/nginx/auth.conf
USER="${BASIC_AUTH_USER:-}"
PASSWORD="${BASIC_AUTH_PASSWORD:-}"

if [ -z "$USER" ] && [ -z "$PASSWORD" ]; then
  echo 'auth_basic off;' > "$AUTH_CONF"
  echo "basic-auth: disabled (BASIC_AUTH_USER / BASIC_AUTH_PASSWORD not set)"
  exit 0
fi

if [ -z "$USER" ] || [ -z "$PASSWORD" ]; then
  echo "basic-auth: set both BASIC_AUTH_USER and BASIC_AUTH_PASSWORD (or neither)" >&2
  exit 1
fi
case "$USER" in *:*) echo "basic-auth: user name must not contain ':'" >&2; exit 1 ;; esac

printf '%s:%s\n' "$USER" "$(openssl passwd -apr1 -stdin <<PASS
$PASSWORD
PASS
)" > /etc/nginx/.htpasswd
chmod 644 /etc/nginx/.htpasswd
printf 'auth_basic "ClaimFlow";\nauth_basic_user_file /etc/nginx/.htpasswd;\n' > "$AUTH_CONF"
echo "basic-auth: enabled for user $USER"
