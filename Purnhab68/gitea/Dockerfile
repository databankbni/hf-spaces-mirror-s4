FROM node:18

WORKDIR /app

COPY package*.json ./
RUN npm install

COPY . .

# Hugging Face'in dış dünyaya açtığı port
EXPOSE 7860

CMD ["npm", "start"]