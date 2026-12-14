FROM python:3.12-slim

WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY . .
EXPOSE 5050

ENV APP_HOST=0.0.0.0
ENV APP_PORT=5050
CMD ["python", "main.py"]
