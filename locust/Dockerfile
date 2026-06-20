# Locust Dockerfile
# Why a dedicated image:
#   - The official locustio/locust image lacks the `requests` library
#     (needed for the on_test_stop event hook that writes benchmark results
#     to the ScaleLens backend).
#   - This image adds report_generator.py for post-run report generation.
FROM python:3.11-slim

WORKDIR /locust

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY locustfile.py .
COPY report_generator.py .
COPY locust.conf .

# reports/ is bind-mounted from the host so reports survive container removal.
RUN mkdir -p /locust/reports

EXPOSE 8089

# Default: run in web-UI mode so the user can control the test interactively.
# Override CMD in docker-compose to run headlessly for specific scenarios.
CMD ["locust", "--config", "/locust/locust.conf"]
