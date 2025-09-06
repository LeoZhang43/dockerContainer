FROM python:3.11-slim

# Set working directory
WORKDIR /app

# Copy Python script into container
COPY fetch_and_process.py /app/

# Create input and output directories
RUN mkdir -p /data/input /data/output

# Define entrypoint and default arguments
ENTRYPOINT ["python", "/app/fetch_and_process.py"]
CMD ["/data/input/urls.txt", "/data/output"]
