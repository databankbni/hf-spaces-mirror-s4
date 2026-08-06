FROM node:20-slim

# Install Chromium and required dependencies for Puppeteer
RUN apt-get update && apt-get install -y \
    chromium \
    fonts-ipafont-gothic fonts-wqy-zenhei fonts-thai-tlwg fonts-kacst fonts-freefont-ttf libxss1 \
    --no-install-recommends \
    && rm -rf /var/lib/apt/lists/*

# The node image already has a non-root user 'node' with UID 1000.
USER node
ENV HOME=/home/node \
    PATH=/home/node/.local/bin:$PATH

WORKDIR /app

# Set environment variables for Puppeteer and Hugging Face port
ENV PUPPETEER_SKIP_CHROMIUM_DOWNLOAD=true \
    PUPPETEER_EXECUTABLE_PATH=/usr/bin/chromium \
    PORT=7860

# Copy package files and install dependencies
COPY --chown=node:node package*.json ./
RUN npm install

# Copy application files
COPY --chown=node:node . .

# Build the TypeScript application
RUN npm run build

# Copy the wrapper script
COPY --chown=node:node wrapper.js ./

# Expose port required by Hugging Face
EXPOSE 7860

# Start the application using our robust wrapper
CMD ["node", "wrapper.js"]
