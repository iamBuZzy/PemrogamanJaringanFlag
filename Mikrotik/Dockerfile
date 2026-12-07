FROM python:3.11-slim

WORKDIR /app

COPY requirements.txt ./
RUN pip install --no-cache-dir -r requirements.txt

COPY run.py ./
COPY app ./app
COPY public ./public
COPY views ./views
COPY certs ./certs

ENV APP_HOST=0.0.0.0
ENV APP_PORT=5000
ENV FLASK_DEBUG=false

EXPOSE 5000

CMD ["python", "run.py"]
