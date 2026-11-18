import type { Seat } from '../types/concert';
import { minimumSeatPrice } from '../hooks/useSeatPricing';

export default function SeatPriceLabel({ seats, failed }: { seats: Seat[] | null; failed: boolean }) {
  if (failed) return '가격 조회 실패';
  if (seats === null) return '가격 확인 중';
  const price = minimumSeatPrice(seats);
  return price === null ? '좌석 없음' : `${price.toLocaleString('ko-KR')}원~`;
}
