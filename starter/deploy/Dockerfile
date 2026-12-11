FROM python:3.12-slim
WORKDIR /app/starter
COPY chief ./chief
COPY config ./config
COPY demo ./demo
RUN mkdir -p /data/inbox /data/out
ENV PYTHONUNBUFFERED=1
EXPOSE 8791
CMD ["python3", "-m", "chief", "--db", "/data/chief.db", "serve", \
     "--host", "0.0.0.0", "--port", "8791"]
