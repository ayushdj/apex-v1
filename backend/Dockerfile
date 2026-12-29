# The server, packaged for any host. It holds no settings or secrets: the host
# passes in every name listed in .env.example when it starts.
FROM python:3.12-slim

ENV PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1
WORKDIR /server

COPY requirements.txt requirements.lock ./
RUN pip install --no-cache-dir --disable-pip-version-check -r requirements.txt -c requirements.lock

COPY app ./app

# Not root, so a break-in can do less. Kubernetes needs the number, not a name.
USER 10001

EXPOSE 8000
# Most hosts choose the port and pass it in PORT.
CMD ["sh", "-c", "exec python -m uvicorn app.api.main:app --host 0.0.0.0 --port ${PORT:-8000}"]
