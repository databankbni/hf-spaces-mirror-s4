FROM docker.io/library/node:20-bullseye

# Use root user for OS installations
USER root

# Install required Chrome/Puppeteer dependencies and unzip
RUN apt-get update && apt-get install -y \
    unzip \
    ca-certificates \
    fonts-liberation \
    libasound2 \
    libatk-bridge2.0-0 \
    libatk1.0-0 \
    libc6 \
    libcairo2 \
    libcups2 \
    libdbus-1-3 \
    libexpat1 \
    libfontconfig1 \
    libgbm1 \
    libgcc1 \
    libglib2.0-0 \
    libgtk-3-0 \
    libnspr4 \
    libnss3 \
    libpango-1.0-0 \
    libpangocairo-1.0-0 \
    libstdc++6 \
    libx11-6 \
    libx11-xcb1 \
    libxcb1 \
    libxcomposite1 \
    libxcursor1 \
    libxdamage1 \
    libxext6 \
    libxfixes3 \
    libxi6 \
    libxrandr2 \
    libxrender1 \
    libxss1 \
    libxtst6 \
    lsb-release \
    wget \
    xdg-utils \
    && rm -rf /var/lib/apt/lists/*

# Set up working directory
WORKDIR /home/node/app

# Copy the zip file
COPY project.zip ./

# Unzip and remove the zip file
RUN unzip project.zip && rm project.zip

# Update hardcoded port 3000 to process.env.PORT (Hugging Face uses 7860)
RUN sed -i 's/const PORT = 3000;/const PORT = process.env.PORT || 7860;/g' server.ts

# Install npm dependencies and build the project
RUN npm install
RUN npm run build

# Change ownership of the app directory to the pre-existing 'node' user (UID 1000)
RUN chown -R node:node /home/node/app

# Switch to the non-root 'node' user for security
USER node

# Expose Hugging Face Space port
ENV PORT=7860
EXPOSE 7860

# Start the application
CMD ["npm", "start"]