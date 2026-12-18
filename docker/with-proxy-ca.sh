#!/bin/sh
# with-proxy-ca.sh COMMAND...: runs COMMAND in an image build trusting the CA of a TLS-inspecting proxy, when the
# build was given one as the secret proxy_ca (docker build --secret id=proxy_ca,src=ca.pem, or docker compose
# build with NIGHTSKILL_CA_BUNDLE set). pip, uv, npm, Node and curl then verify HTTPS against the system roots plus
# that CA. The CA is a build secret: it is not left in the image. Without one the command runs as it is.
ca="${PROXY_CA_FILE:-/run/secrets/proxy_ca}"  # PROXY_CA_FILE: for its tests
pem=/tmp/with-proxy-ca.pem
if [ -s "$ca" ] && grep -q "BEGIN CERTIFICATE" "$ca"; then
  roots=""
  for f in /etc/ssl/certs/ca-certificates.crt /etc/ssl/cert.pem; do
    if [ -s "$f" ]; then roots="$f"; break; fi
  done
  cat $roots "$ca" > "$pem"
  export PIP_CERT="$pem" SSL_CERT_FILE="$pem" REQUESTS_CA_BUNDLE="$pem" CURL_CA_BUNDLE="$pem" \
         NODE_EXTRA_CA_CERTS="$ca" npm_config_cafile="$pem"
  echo "with-proxy-ca: trusting the proxy CA given to this build" >&2
fi
"$@"
code=$?
rm -f "$pem"
exit $code
