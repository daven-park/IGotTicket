FROM node:24-alpine
WORKDIR /app

# 의존성 캐싱
COPY package*.json ./
RUN npm install

COPY . .

EXPOSE 5173

# --host: 컨테이너 외부(브라우저)에서 접근 가능하도록
CMD ["npm", "run", "dev", "--", "--host"]
