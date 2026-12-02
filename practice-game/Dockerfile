FROM eclipse-temurin:21-jdk-alpine AS build
WORKDIR /app
COPY backend/gradlew backend/gradlew
COPY backend/gradle backend/gradle
COPY backend/src/main backend/src/main
COPY practice-game/build.gradle practice-game/settings.gradle practice-game/
COPY practice-game/src/main practice-game/src/main
RUN --mount=type=cache,target=/root/.gradle sh backend/gradlew -p practice-game bootJar --quiet

FROM eclipse-temurin:21-jre-alpine
WORKDIR /app
COPY --from=build /app/practice-game/build/libs/practice-game.jar app.jar
USER 65532
EXPOSE 8080
ENTRYPOINT ["java","-jar","app.jar"]
