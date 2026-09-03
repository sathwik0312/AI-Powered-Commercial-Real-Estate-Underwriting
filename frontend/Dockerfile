FROM node:20-alpine AS build
WORKDIR /app
COPY package.json package-lock.json ./
RUN npm ci
COPY . .

# Vite inlines import.meta.env.VITE_* vars into the JS bundle at build time,
# so this has to be a build ARG (not a runtime .env) — same
# NEXT_PUBLIC_API_URL / VITE_API_BASE_URL build-time-inlining fix as the
# other two projects. The actual var this app reads is VITE_API_URL
# (frontend/src/App.jsx), not VITE_API_BASE_URL.
ARG VITE_API_URL
ENV VITE_API_URL=$VITE_API_URL
RUN npm run build

FROM nginx:alpine
COPY --from=build /app/dist /usr/share/nginx/html
COPY nginx.conf /etc/nginx/conf.d/default.conf
EXPOSE 80
CMD ["nginx", "-g", "daemon off;"]
