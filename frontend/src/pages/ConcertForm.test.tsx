import { cleanup, fireEvent, render, screen } from '@testing-library/react';
import { MemoryRouter, Route, Routes } from 'react-router-dom';
import { afterEach, describe, expect, it, vi } from 'vitest';
import { getConcertById, getSeats } from '../api/concert';
import ConcertForm from './ConcertForm';

vi.mock('../api/concert', () => ({
  getConcertById: vi.fn(),
  getSeats: vi.fn(),
}));

afterEach(cleanup);

describe('UIR-04 list navigation', () => {
  it('returns to admin when the concert form cannot load', async () => {
    vi.mocked(getConcertById).mockRejectedValueOnce(new Error());
    vi.mocked(getSeats).mockResolvedValueOnce([]);
    render(
      <MemoryRouter initialEntries={['/admin/concerts/1/edit']}>
        <Routes>
          <Route path="/admin/concerts/:id/edit" element={<ConcertForm />} />
          <Route path="/admin" element={<p>Admin destination</p>} />
        </Routes>
      </MemoryRouter>,
    );

    fireEvent.click(await screen.findByRole('button', { name: '관리자로 돌아가기' }));
    expect(await screen.findByText('Admin destination')).toBeTruthy();
  });
});
