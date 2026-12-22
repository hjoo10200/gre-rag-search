FROM python:3.12-slim

WORKDIR /workspace
COPY requirements.txt /tmp/requirements.txt
RUN python -m pip install --no-cache-dir -r /tmp/requirements.txt

ENTRYPOINT ["python", "evaluation/evaluate.py"]
