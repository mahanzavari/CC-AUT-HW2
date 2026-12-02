ARG PYTHON_BASE=python:3.12
FROM ${PYTHON_BASE}
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY app.py .
CMD ["python", "app.py"]
