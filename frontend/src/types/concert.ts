export type SeatGrade = 'VIP' | 'R' | 'S' | 'A';
export type SeatStatus = 'AVAILABLE' | 'RESERVED' | 'SOLD';
export type ConcertStatus = 'AVAILABLE' | 'SOLD_OUT' | 'ENDED';

export interface Concert {
  id: number;
  title: string;
  artist: string;
  venue: string;
  concertDate: string;
  totalSeats: number;
  availableSeats: number;
  price: number;
  imageUrl?: string;
  status: ConcertStatus;
}

export interface Seat {
  id: number;
  concertId: number;
  section: string;
  row: string;
  number: number;
  grade: SeatGrade;
  price: number;
  status: SeatStatus;
}

/** 좌석 구성 플랜 — ConcertCreateRequest/UpdateRequest의 seatPlans 항목 */
export interface SeatPlan {
  section: string;    // 구역명 (max 10)
  grade: SeatGrade;   // VIP | R | S | A
  price: number;      // 해당 등급 가격
  seatCount: number;  // 해당 구역 총 좌석 수
  seatsPerRow: number; // 한 행의 좌석 수
}
