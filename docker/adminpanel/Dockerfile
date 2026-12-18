# Acme CRM: a Django admin with no API, for nightskill to learn (docker compose service `adminpanel`).
# The app lives in nightskill/demo/acme_crm, so `nightskill demo` can run the same one without Docker.
FROM python:3.12-slim
WORKDIR /app
COPY docker/adminpanel/requirements.txt .
# Behind a TLS-inspecting proxy, pip trusts its CA given as the build secret proxy_ca (docker/with-proxy-ca.sh).
COPY docker/with-proxy-ca.sh /usr/local/bin/with-proxy-ca
RUN --mount=type=secret,id=proxy_ca with-proxy-ca pip install --no-cache-dir -r requirements.txt
COPY nightskill/demo/acme_crm/ .
RUN python manage.py migrate --noinput >/dev/null && python manage.py seed
EXPOSE 8000
CMD ["python", "manage.py", "runserver", "--insecure", "0.0.0.0:8000"]
