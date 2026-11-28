FROM node:22-alpine AS build
WORKDIR /app
COPY package.json package-lock.json ./
RUN npm ci --no-audit --no-fund
COPY . .
RUN npm run build

FROM nginx:1.27-alpine
# openssl hashes the basic-auth password at container start.
RUN apk add --no-cache openssl
COPY --chmod=755 basic-auth.sh /docker-entrypoint.d/15-basic-auth.sh
COPY nginx.conf /etc/nginx/templates/default.conf.template
COPY --from=build /app/dist /usr/share/nginx/html
# API_UPSTREAM is substituted into nginx.conf at container start (nginx envsubst templates).
ENV API_UPSTREAM=http://backend:8000 \
    API_KEY=""
EXPOSE 8080
