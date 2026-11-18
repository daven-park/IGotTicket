import { afterEach, expect, it, vi } from 'vitest';
import { cleanup, fireEvent, render, screen } from '@testing-library/react';
import Inquiry from './Inquiry';
import { getMyInquiries } from '../api/inquiry';
vi.mock('../api/inquiry', () => ({ getMyInquiries: vi.fn(), createInquiry: vi.fn() }));
afterEach(cleanup);
it('UX-04 displays empty inquiries and expands API-provided answers', async () => {
  vi.mocked(getMyInquiries).mockResolvedValueOnce([]); render(<Inquiry />);
  expect(await screen.findByText('문의 내역이 없습니다')).toBeTruthy();
  fireEvent.click(screen.getByRole('button', { name: '문의 작성' })); expect(screen.getByPlaceholderText('문의 제목을 입력하세요')).toBeTruthy(); cleanup();
  vi.mocked(getMyInquiries).mockResolvedValue([{ id: 1, title: 'Question', content: 'Question content', answer: 'Answer content', status: 'ANSWERED', createdAt: '2026-11-18T00:00:00Z' }] as never);
  render(<Inquiry />); fireEvent.click(await screen.findByRole('button', { name: /Question/ }));
  expect(screen.getByText('Answer content')).toBeTruthy();
});
