# Acme CRM: a Django admin with no API, for nightskill to learn (docker compose service `adminpanel`).
# The app lives in nightskill/demo/acme_crm, so `nightskill demo` can run the same one without Docker.
FROM python:3.12-slim
WORKDIR /app
COPY docker/adminpanel/requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY nightskill/demo/acme_crm/ .
RUN python manage.py migrate --noinput >/dev/null && python manage.py seed
EXPOSE 8000
CMD ["python", "manage.py", "runserver", "--insecure", "0.0.0.0:8000"]
