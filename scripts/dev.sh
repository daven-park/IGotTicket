#!/bin/bash
# 전체 개발 환경 시작
# 사용법:
#   ./scripts/dev.sh          # 빌드 없이 시작
#   ./scripts/dev.sh --build  # 이미지 재빌드 후 시작

set -e

ROOT_DIR="$(cd "$(dirname "$0")/.." && pwd)"
cd "$ROOT_DIR"

# JWT_SECRET 필수 확인
if [ -z "$JWT_SECRET" ]; then
  if [ -f ".env" ]; then
    export $(grep -v '^#' .env | xargs)
  fi
fi

if [ -z "$JWT_SECRET" ]; then
  echo "[ERROR] JWT_SECRET 환경변수가 필요합니다."
  echo "  방법 1: export JWT_SECRET=your-secret-key-32bytes"
  echo "  방법 2: 루트에 .env 파일 생성 후 JWT_SECRET=... 추가"
  exit 1
fi

echo "Starting all services..."
docker compose up -d "$@"

echo ""
echo "Services running:"
echo "  Frontend : http://localhost:5173"
echo "  Backend  : http://localhost:8080"
echo "  PostgreSQL: localhost:5432"
echo "  Redis    : localhost:6379"
echo ""
echo "Logs: docker compose logs -f"
echo "Stop: docker compose down"
