FROM python:3.11-slim


# Working directory inside container
WORKDIR /usr/src/app


# Install OS deps needed for building psycopg2 and bcrypt
RUN apt-get update \
&& apt-get install -y gcc libpq-dev build-essential --no-install-recommends \
&& rm -rf /var/lib/apt/lists/*


# Copy requirements and install
COPY requirements.txt ./
RUN pip install --no-cache-dir -r requirements.txt


# Copy application code into container (important: into ./app so module name is 'app')
COPY app ./app


# Expose port
EXPOSE 8000


# Run as a package (app.main)
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
