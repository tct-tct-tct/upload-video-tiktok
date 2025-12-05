# Use Python 3.11 slim image
FROM python:3.11-slim

# Set working directory
WORKDIR /app

# Install system dependencies for Playwright Chromium
RUN apt-get update && apt-get install -y \
    git \
    curl \
    wget \
    gnupg \
    ca-certificates \
    fonts-liberation \
    fonts-unifont \
    libasound2 \
    libatk-bridge2.0-0 \
    libatk1.0-0 \
    libatspi2.0-0 \
    libcups2 \
    libdbus-1-3 \
    libdrm2 \
    libgbm1 \
    libgtk-3-0 \
    libnspr4 \
    libnss3 \
    libwayland-client0 \
    libxcomposite1 \
    libxdamage1 \
    libxfixes3 \
    libxkbcommon0 \
    libxrandr2 \
    libglib2.0-0 \
    libnss3 \
    libxss1 \
    libxtst6 \
    libpango-1.0-0 \
    libcairo2 \
    libasound2 \
    libatspi2.0-0 \
    xdg-utils \
    && rm -rf /var/lib/apt/lists/*

# Install Node.js 18.x
RUN curl -fsSL https://deb.nodesource.com/setup_18.x | bash - \
    && apt-get install -y nodejs \
    && rm -rf /var/lib/apt/lists/*

# Copy requirements first (for better caching)
COPY requirements.txt .

# Install Python dependencies
RUN pip install --no-cache-dir -r requirements.txt

# Install Playwright and Chromium (without auto install-deps)
RUN pip install playwright==1.40.0 \
    && playwright install chromium --with-deps || playwright install chromium

# Copy application code
COPY . .

# Install Node.js dependencies for signature generation
WORKDIR /app/tiktok_uploader/tiktok-signature
RUN npm install

# Back to app directory
WORKDIR /app

# Create necessary directories
RUN mkdir -p /tmp/tiktok_uploads && \
    mkdir -p /app/data

# Initialize analytics database (create empty db file)
RUN touch /app/analytics.db && chmod 666 /app/analytics.db

# Expose port
EXPOSE 5050

# Set environment variables
ENV PYTHONUNBUFFERED=1
ENV FLASK_APP=app.py
ENV ANALYTICS_DB_PATH=/app/analytics.db

# Health check
HEALTHCHECK --interval=30s --timeout=10s --start-period=40s --retries=3 \
    CMD curl -f http://localhost:5050/health || exit 1

# Run the application
CMD ["python", "app.py"]
