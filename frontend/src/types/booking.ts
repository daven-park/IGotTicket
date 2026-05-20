import { Concert, Seat } from './concert';

export type BookingStatus = 'CONFIRMED' | 'CANCELLED';

export interface BookingRequest {
  concertId: number;
  seatId: number;
}

export interface Booking {
  id: number;
  concert: Concert;
  seat: Seat;
  userId: number;
  status: BookingStatus;
  bookedAt: string;
  totalPrice: number;
}
