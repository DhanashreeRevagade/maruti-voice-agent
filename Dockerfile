# Image for LiveKit Cloud agent hosting (also runs on any Docker host)
FROM python:3.12-slim
ENV PYTHONUNBUFFERED=1
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY agent ./agent
RUN python -m agent.main download-files
CMD ["python", "-m", "agent.main", "start"]
