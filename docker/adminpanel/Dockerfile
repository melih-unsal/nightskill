# Acme CRM: a Django admin with no API, for nightskill to learn (docker compose service `adminpanel`).
FROM python:3.12-slim
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY . .
RUN python manage.py migrate --noinput >/dev/null && python manage.py seed
EXPOSE 8000
CMD ["python", "manage.py", "runserver", "--insecure", "0.0.0.0:8000"]
