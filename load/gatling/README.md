# Queue SSE Gatling Load Test

이 프로젝트는 Phase 4 queue의 SSE 경로를 k6 snapshot fallback 부하와 분리해 검증한다.

- 대상: 사전 인증된 사용자의 `queue enter → SSE READY event → queue exit`
- 제외: 로그인/계정 생성 부하. 이것은 `scripts/load/phase4-queue-enter.js`로 별도 검증한다.
- 이유: 로그인 bulkhead의 의도된 `429`가 SSE 연결·이벤트 전달 결과를 가리지 않도록 하기 위해서다.

Gatling은 Gradle의 별도 프로젝트다. 백엔드의 `test` 태스크나 Spring 의존성에는 포함되지 않는다.

> Java 21에서는 Gatling 실행 JVM에 `--add-opens` 옵션이 필요하다. 이 프로젝트의
> `build.gradle`이 옵션을 포함하므로, 설정이 반영된 버전을 복사한 뒤에는 별도 JVM 옵션을 줄 필요가 없다.

## 실행 순서

대상은 Dev App VM의 내부 IP다. 각 명령이 실행되는 위치를 별도로 표시한다.

```bash
# 1. 로컬 Mac: private repository를 load VM에서 clone하지 않는다.
#    Gatling 실행에 필요한 소스와 backend Gradle wrapper만 복사한다.
gcloud compute ssh ticketing-k6-load \
  --project virtual-room-504602 --zone asia-northeast3-a --tunnel-through-iap \
  --command 'mkdir -p ~/virtual-room/backend ~/virtual-room/load ~/virtual-room/scripts/load'

gcloud compute scp --recurse backend/gradle \
  ticketing-k6-load:~/virtual-room/backend/ \
  --project virtual-room-504602 --zone asia-northeast3-a --tunnel-through-iap
gcloud compute scp backend/gradlew \
  ticketing-k6-load:~/virtual-room/backend/ \
  --project virtual-room-504602 --zone asia-northeast3-a --tunnel-through-iap
gcloud compute scp --recurse load/gatling \
  ticketing-k6-load:~/virtual-room/load/ \
  --project virtual-room-504602 --zone asia-northeast3-a --tunnel-through-iap
gcloud compute scp scripts/load/seed-phase4-queue-users.sh scripts/load/prepare-phase4-queue-tokens.sh \
  ticketing-k6-load:~/virtual-room/scripts/load/ \
  --project virtual-room-504602 --zone asia-northeast3-a --tunnel-through-iap
```

```bash
# 2. load VM: JDK 21을 설치한다. Debian 기본 저장소에는 없으므로 Temurin 저장소를 사용한다.
sudo apt-get update
sudo apt-get install -y wget apt-transport-https gpg
wget -qO - https://packages.adoptium.net/artifactory/api/gpg/key/public \
  | gpg --dearmor \
  | sudo tee /etc/apt/trusted.gpg.d/adoptium.gpg > /dev/null
echo "deb https://packages.adoptium.net/artifactory/deb $(awk -F= '/^VERSION_CODENAME/{print$2}' /etc/os-release) main" \
  | sudo tee /etc/apt/sources.list.d/adoptium.list
sudo apt-get update
sudo apt-get install -y temurin-21-jdk
java -version
```

```bash
# 3. load VM: 테스트 계정을 준비한다. 한 번만 실행하면 된다.
#    이미 같은 RUN_ID 계정을 seed 했다면 생략한다.
RUN_ID=phase4-sse-500
BASE_URL=http://10.10.0.2:8080
USER_COUNT=500

read -r -s -p 'Load-test credential: ' LOAD_TEST_CREDENTIAL; printf '\n'
export RUN_ID BASE_URL USER_COUNT LOAD_TEST_CREDENTIAL
bash scripts/load/seed-phase4-queue-users.sh
unset LOAD_TEST_CREDENTIAL
```

```bash
# 4. load VM: JWT CSV를 순차 준비한다. 토큰 파일은 Git에 올리지 말고 테스트 후 삭제한다.
read -r -s -p 'Load-test credential: ' LOAD_TEST_CREDENTIAL; printf '\n'
export LOAD_TEST_CREDENTIAL

RUN_ID=phase4-sse-500 \
BASE_URL=http://10.10.0.2:8080 \
USER_COUNT=500 \
OUTPUT_FILE=$HOME/tokens-phase4-sse-500.csv \
bash scripts/load/prepare-phase4-queue-tokens.sh

unset LOAD_TEST_CREDENTIAL
```

```bash
# 5. load VM: 100명 smoke 후 500명 본 실행.
#    backend Gradle wrapper를 재사용하므로 load VM에 Gradle을 별도로 설치할 필요가 없다.
backend/gradlew -p load/gatling gatlingRun \
  --simulation com.ticketing.load.QueueSseAdmissionSimulation \
  -DbaseUrl=http://10.10.0.2:8080 \
  -DconcertId=1 \
  -Dusers=100 \
  -DtokenFile=$HOME/tokens-phase4-sse-500.csv \
  -DreadyTimeoutSeconds=180
```

500명 실행은 위 명령의 `-Dusers=500`으로 바꾼다. `queue.max-concurrent=50`,
`admit-rate-per-second=5`면 마지막 사용자의 READY는 약 100초가 걸리므로 timeout은 최소 180초로 둔다.

## 통과 기준과 결과 해석

- `queue enter`, `queue status SSE`, `queue exit`은 각각 실패 0건이어야 한다.
- 전체 실패율은 1% 미만이어야 한다.
- Gatling HTML report의 `queue status SSE` 응답 시간은 **SSE 연결을 맺은 뒤 READY 이벤트를 받을 때까지의 시간**으로 해석한다. HTTP snapshot의 단발 응답 시간과 비교하면 안 된다.
- 완료 후 App VM에서 `ZCARD queue:{1}:waiting`, `SCARD queue:{1}:active`가 0인지와 backend Redis timeout/Unhandled exception 로그를 함께 기록한다.

## 보안 및 정리

`tokens-*.csv`에는 bearer JWT가 들어간다. 권한은 `600`으로 만들며, 실행 후 삭제한다.

```bash
# load VM
rm -f ~/tokens-phase4-sse-500.csv
```
