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
