import { cleanup, fireEvent, render, screen } from '@testing-library/react';
import { MemoryRouter, Route, Routes } from 'react-router-dom';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import RealLobby from './RealLobby';
import { room, templates } from '../features/real/fixtures';

const { getRealTemplates, getActiveRealRoom, createRealRoom } = vi.hoisted(() => ({
  getRealTemplates: vi.fn(),
  getActiveRealRoom: vi.fn(),
  createRealRoom: vi.fn(),
}));
vi.mock('../api/real', async (importOriginal) => ({
  ...await importOriginal<typeof import('../api/real')>(),
  getRealTemplates,
  getActiveRealRoom,
  createRealRoom,
}));

function showLobby() {
  render(
    <MemoryRouter initialEntries={['/real']}>
      <Routes>
        <Route path="/real" element={<RealLobby />} />
        <Route path="/real/42" element={<h1>공연 상세 목적지</h1>} />
      </Routes>
    </MemoryRouter>,
  );
}

beforeEach(() => {
  getRealTemplates.mockReset().mockResolvedValue(templates);
  getActiveRealRoom.mockReset().mockResolvedValue(null);
  createRealRoom.mockReset().mockResolvedValue(room);
});
afterEach(cleanup);

describe('UIR-REAL-10', () => {
  it('disables unavailable seat options and labels them as coming soon', async () => {
    showLobby();

    await screen.findByRole('radio', { name: '300석' });
    for (const seats of ['300', '500', '1,000']) {
      expect(screen.getByRole<HTMLInputElement>('radio', { name: `${seats}석` }).disabled).toBe(false);
    }
    for (const seats of ['3,000', '5,000', '10,000']) {
      expect(screen.getByRole<HTMLInputElement>('radio', { name: `${seats}석 추후 예정` }).disabled).toBe(true);
    }
    expect(screen.getByText('3,000석 이상은 부하 테스트로 확인한 뒤 엽니다')).toBeTruthy();

    fireEvent.click(screen.getByRole('button', { name: '방 만들고 공연 정보 보기' }));
    expect(await screen.findByRole('heading', { name: '공연 상세 목적지' })).toBeTruthy();
    expect(createRealRoom).toHaveBeenCalledWith({ templateId: 'last-train', seatCount: 300, botCount: 1000, waitMinutes: 5 });
  });

  it('uses server availability and submits the chosen difficulty and template', async () => {
    getRealTemplates.mockResolvedValue({
      ...templates,
      seatOptions: templates.seatOptions.map((option) => ({ ...option, available: option.seatCount <= 3000 })),
    });
    showLobby();

    const concert = await screen.findByRole('combobox', { name: '공연 및 장소' });
    fireEvent.change(concert, { target: { value: 'wave-band' } });
    fireEvent.click(screen.getByRole('radio', { name: '3,000석' }));
    fireEvent.change(screen.getByRole('combobox', { name: '봇 수' }), { target: { value: '3000' } });
    fireEvent.change(screen.getByRole('combobox', { name: '대기 시간' }), { target: { value: '1' } });
    expect(screen.getByText('1.00:1')).toBeTruthy();

    fireEvent.click(screen.getByRole('button', { name: '방 만들고 공연 정보 보기' }));
    expect(await screen.findByRole('heading', { name: '공연 상세 목적지' })).toBeTruthy();
    expect(createRealRoom).toHaveBeenCalledWith({ templateId: 'wave-band', seatCount: 3000, botCount: 3000, waitMinutes: 1 });
  });

  it('links to an active room without creating another one', async () => {
    getActiveRealRoom.mockResolvedValue(room);
    showLobby();

    fireEvent.click(await screen.findByRole('link', { name: '진행 중인 방으로 이동' }));
    expect(screen.getByRole('heading', { name: '공연 상세 목적지' })).toBeTruthy();
    expect(createRealRoom).not.toHaveBeenCalled();
  });

  it('recovers the active room after another tab creates it', async () => {
    getActiveRealRoom.mockResolvedValueOnce(null).mockResolvedValueOnce(room);
    createRealRoom.mockRejectedValueOnce({ response: { data: { code: 'REAL_ROOM_ACTIVE' } } });
    showLobby();

    fireEvent.click(await screen.findByRole('button', { name: '방 만들고 공연 정보 보기' }));
    expect((await screen.findByRole('link', { name: '진행 중인 방으로 이동' })).getAttribute('href')).toBe('/real/42');
    expect(getActiveRealRoom).toHaveBeenCalledTimes(2);
  });

  it('allows retrying lobby setup after the active room lookup fails', async () => {
    getActiveRealRoom.mockRejectedValueOnce(new Error('Unavailable'));
    showLobby();

    expect((await screen.findByRole('alert')).textContent).toBe('방 설정을 불러오지 못했습니다.');
    fireEvent.click(screen.getByRole('button', { name: '다시 불러오기' }));
    expect(await screen.findByRole('button', { name: '방 만들고 공연 정보 보기' })).toBeTruthy();
  });

  it('reports a server-side seat lock without leaving the lobby', async () => {
    createRealRoom.mockRejectedValueOnce({ response: { data: { code: 'REAL_SEATS_LOCKED' } } });
    showLobby();

    fireEvent.click(await screen.findByRole('button', { name: '방 만들고 공연 정보 보기' }));
    expect((await screen.findByRole('alert')).textContent).toBe('선택한 좌석 수는 아직 열리지 않았습니다.');
    expect(screen.getByRole<HTMLButtonElement>('button', { name: '방 만들고 공연 정보 보기' }).disabled).toBe(false);
  });

  it('disables creation when the server has locked every seat option', async () => {
    getRealTemplates.mockResolvedValue({
      ...templates,
      seatOptions: templates.seatOptions.map((option) => ({ ...option, available: false })),
    });
    showLobby();

    const create = await screen.findByRole<HTMLButtonElement>('button', { name: '방 만들고 공연 정보 보기' });
    expect(create.disabled).toBe(true);
    fireEvent.click(create);
    expect(createRealRoom).not.toHaveBeenCalled();
  });

  it('lets the user try again when a conflicting room can no longer be recovered', async () => {
    createRealRoom.mockRejectedValueOnce({ response: { data: { code: 'REAL_ROOM_ACTIVE' } } });
    getActiveRealRoom.mockResolvedValueOnce(null).mockRejectedValueOnce(new Error('Unavailable'));
    showLobby();

    const create = await screen.findByRole<HTMLButtonElement>('button', { name: '방 만들고 공연 정보 보기' });
    fireEvent.click(create);
    expect((await screen.findByRole('alert')).textContent).toBe('방을 만들지 못했습니다. 다시 시도해 주세요.');
    expect(create.disabled).toBe(false);
  });
});
