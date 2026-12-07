# syntax=docker/dockerfile:1.7
FROM eclipse-temurin:21-jdk-alpine AS builder
WORKDIR /app

COPY --chmod=0755 gradlew .
COPY gradle gradle
COPY external-concert-catalog/build.gradle external-concert-catalog/settings.gradle external-concert-catalog/
COPY src/main/java src/main/java
COPY external-concert-catalog/src/main external-concert-catalog/src/main
RUN --mount=type=cache,target=/root/.gradle \
    ./gradlew -p external-concert-catalog bootJar --no-daemon

FROM eclipse-temurin:21-jre-alpine
WORKDIR /app
COPY --from=builder /app/external-concert-catalog/build/libs/external-concert-catalog.jar app.jar
USER 10001:10001
EXPOSE 8080
ENTRYPOINT ["java", "-jar", "app.jar"]
