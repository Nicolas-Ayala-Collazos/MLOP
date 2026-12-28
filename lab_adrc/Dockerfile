FROM python:3.12-slim-bookworm
WORKDIR /app
COPY requirements.txt ./requirements.txt
RUN python -m pip install --no-cache-dir -r requirements.txt
COPY lab_adrc/ ./lab_adrc/
USER 10001:10001
EXPOSE 8081
CMD ["python", "-B", "-m", "lab_adrc.servidor", "--bind", "0.0.0.0"]
