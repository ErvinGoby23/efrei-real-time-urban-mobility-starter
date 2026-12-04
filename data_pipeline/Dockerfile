FROM python:3.11-slim
WORKDIR /app
COPY data_pipeline/requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY data_pipeline ./data_pipeline
COPY database ./database
COPY starter ./starter
RUN useradd --create-home app && mkdir data && chown app data
USER app
CMD ["python", "-m", "data_pipeline.run", "--interval", "300"]
