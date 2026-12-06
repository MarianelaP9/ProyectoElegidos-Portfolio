# 1) Compilar la app con Vite
FROM node:24-alpine AS build
WORKDIR /app
COPY package.json package-lock.json ./
RUN --mount=type=cache,id=elegidos-portfolio-npm,sharing=locked,target=/root/.npm npm ci --no-audit --no-fund
COPY . .
ARG VITE_STUDENT_EMAIL_DOMAIN=campus.example.test
ENV VITE_STUDENT_EMAIL_DOMAIN=$VITE_STUDENT_EMAIL_DOMAIN
RUN npm run build

# 2) Servir el resultado con Nginx
FROM nginx:alpine
COPY nginx.conf /etc/nginx/conf.d/default.conf
COPY --from=build /app/dist /usr/share/nginx/html
EXPOSE 80
