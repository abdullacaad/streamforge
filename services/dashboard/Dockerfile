FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    STREAMLIT_SERVER_HEADLESS=true \
    STREAMLIT_SERVER_ADDRESS=0.0.0.0 \
    STREAMLIT_SERVER_PORT=8501

WORKDIR /app

COPY services/dashboard/requirements.txt /app/services/dashboard/requirements.txt
RUN pip install --no-cache-dir -r /app/services/dashboard/requirements.txt

COPY services/dashboard /app/services/dashboard

RUN useradd --create-home --uid 10001 dashboard
USER 10001:10001

EXPOSE 8501
CMD ["streamlit", "run", "services/dashboard/app.py"]
