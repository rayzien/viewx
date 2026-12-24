# Use the official Playwright image for Python
FROM mcr.microsoft.com/playwright/python:v1.42.0-jammy

# Set working directory
WORKDIR /app

# Copy requirements and install
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Copy the rest of the application code
COPY . .

# Ensure browsers are installed (Playwright requirement)
RUN playwright install chromium

# Expose the port for your Flask app
EXPOSE 8080

# Start the application
CMD ["python", "main.py"]
