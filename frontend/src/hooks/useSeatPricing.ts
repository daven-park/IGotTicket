import { useEffect, useState } from 'react';
import { getSeats } from '../api/concert';
import type { Seat } from '../types/concert';

export function minimumSeatPrice(seats: Seat[]): number | null {
  if (seats.length === 0) return null;
  return Math.min(...seats.map(seat => seat.price));
}

export function useSeatPricing(concertId: number) {
  const [seats, setSeats] = useState<Seat[] | null>(null);
  const [failed, setFailed] = useState(false);
  useEffect(() => {
    let active = true;
    setSeats(null);
    setFailed(false);
    getSeats(concertId).then(rows => {
      if (active) setSeats(rows);
    }).catch(() => {
      if (active) setFailed(true);
    });
    return () => { active = false; };
  }, [concertId]);
  return { seats, failed };
}
