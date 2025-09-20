FROM python:3.11-slim
WORKDIR /app
COPY ship_proxy.py .
EXPOSE 8080
CMD ["python", "ship_proxy.py", "offshore", "9999", "8080"]
