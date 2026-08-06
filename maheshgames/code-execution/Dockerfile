FROM node:18-bullseye

# Install OpenJDK 17, GCC/G++ compilers, and Python
RUN apt-get update && apt-get install -y \
    openjdk-17-jdk \
    build-essential \
    python3 \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app

# Copy configurations and install dependencies
COPY package.json ./
RUN npm install

# Copy the server file
COPY server.js ./

ENV PORT=7860
EXPOSE 7860

CMD ["node", "server.js"]