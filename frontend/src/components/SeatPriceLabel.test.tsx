import { cleanup, render, screen } from '@testing-library/react';
import { afterEach, describe, expect, it } from 'vitest';
import SeatPriceLabel from './SeatPriceLabel';
import type { Seat } from '../types/concert';

afterEach(cleanup);
describe('PRICE-03 price labels', () => {
  it('distinguishes loading, failed, absent and actual minimum price', () => {
    const { rerender } = render(<SeatPriceLabel seats={null} failed={false} />);
    expect(screen.getByText('가격 확인 중')).toBeTruthy();
    rerender(<SeatPriceLabel seats={null} failed />);
    expect(screen.getByText('가격 조회 실패')).toBeTruthy();
    rerender(<SeatPriceLabel seats={[]} failed={false} />);
    expect(screen.getByText('좌석 없음')).toBeTruthy();
    const seat: Seat = { id: 1, concertId: 1, section: 'A', row: '1', number: 1, grade: 'VIP', price: 50000, status: 'AVAILABLE' };
    rerender(<SeatPriceLabel seats={[seat, { ...seat, id: 2, price: 70000 }]} failed={false} />);
    expect(screen.getByText('50,000원~')).toBeTruthy();
    expect(screen.queryByText('70,000원~')).toBeNull();
  });
});
