import { act, cleanup, fireEvent, render, screen } from '@testing-library/react';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { CaptchaPanel, GameOverDialog, PosterPuzzle, RoundTimeTable, SeatSelection, formatTime } from './PracticePanels';
import { DateSelection, SectionSelection } from './FlowSelections';
import { SourceSeatMap } from './SourceSeatMap';
import { PracticeRanking, PracticeRegistration, PracticeServerRecords, UploadFeedback } from './PracticeBackendPanels';
import { VENUES } from './engine';
import { usePracticeGame } from './usePracticeGame';
import { MAX_OVERVIEW_SEATS } from './roundSections';
import type { UploadState } from './usePracticeBackend';

const times = { dateMs: 100, captchaMs: 200, puzzleMs: 300, sectionMs: 400, seatMs: 500, totalMs: 1500 };
const request = { mode: 'practice' as const, siteId: 'basic' as const, venueId: 'kspo-dome' as const, reachedRound: 1, totalMs: 100 };
const idle: UploadState = { status: 'idle', ownerId: null, request: null };
beforeEach(() => {
  Object.defineProperty(HTMLDialogElement.prototype, 'showModal', { configurable: true, value: vi.fn() });
  Object.defineProperty(HTMLDialogElement.prototype, 'close', { configurable: true, value: vi.fn() });
  vi.spyOn(HTMLDialogElement.prototype, 'showModal').mockImplementation(function (this: HTMLDialogElement) { this.open = true; });
  vi.spyOn(HTMLDialogElement.prototype, 'close').mockImplementation(function (this: HTMLDialogElement) { this.open = false; });
});
afterEach(cleanup);

describe('PRAC-02·03·05·07·13·14 화면 입력과 기록', () => {
  it('UIR-MK-19 shows puzzle and seat feedback while rejecting invalid actions', () => {
    vi.useFakeTimers({ now: new Date('2026-06-08T00:00:00Z'), toFake: ['Date', 'performance', 'setInterval', 'clearInterval'] });
    function GamePanels() {
      const controller = usePracticeGame(42);
      const { game } = controller;
      if (game.phase === 'READY') return <button onClick={() => controller.start({ venueId: 'kspo-dome', siteId: 'basic', mode: 'practice', sourceContent: { posters: [], seats: [{ id: 1, section: 'A구역', row: '1', number: 1, grade: 'R' }] } })}>시작</button>;
      return <>
        {game.phase === 'CAPTCHA' && <CaptchaPanel code={game.captcha} seedMode onSubmit={controller.submitCaptcha} />}
        {game.phase === 'POSTER_PUZZLE' && <PosterPuzzle target={game.puzzleTarget} poster={null} seedMode confirmLabel="다음" onSubmit={controller.submitPuzzle} />}
        {game.phase === 'SEAT_SELECT' && <SeatSelection venue={VENUES[0]} totalSeats={game.totalSeats} openSeats={game.openSeats} seats={game.seats} selectedSection={null} onSubmit={controller.submitSeat} />}
        {game.message && <p role="alert">{game.message}</p>}
        {game.phase === 'GAME_OVER' && <p>기한 종료</p>}
      </>;
    }

    try {
      render(<GamePanels />);
      fireEvent.click(screen.getByRole('button', { name: '시작' }));
      const captcha = screen.getByTestId('practice-captcha');
      const oldCode = captcha.dataset.code;
      const input = screen.getByLabelText('보안문자 입력') as HTMLInputElement;
      fireEvent.change(input, { target: { value: 'wrong' } });
      fireEvent.click(screen.getByRole('button', { name: '입력 완료' }));
      expect(captcha.dataset.code).not.toBe(oldCode);
      expect(input.value).toBe('');
      fireEvent.change(input, { target: { value: captcha.dataset.code!.toLowerCase() } });
      fireEvent.click(screen.getByRole('button', { name: '입력 완료' }));

      expect(screen.getByRole('status').textContent).toBe('조각을 빈 칸에 맞춰 주세요.');
      fireEvent.click(screen.getByRole('button', { name: '다음' }));
      expect(screen.getByRole('alert').textContent).toBe('퍼즐 조각을 빈 칸에 맞춰 주세요');
      fireEvent.change(screen.getByLabelText('퍼즐 조각 위치'), { target: { value: screen.getByTestId('practice-puzzle-gap').dataset.position } });
      expect(screen.getByRole('status').textContent).toBe('조각을 맞췄습니다.');
      fireEvent.click(screen.getByRole('button', { name: '다음' }));

      expect(screen.getByRole('list', { name: '좌석 범례' }).textContent).toBe('예매 불가예매 가능선택');
      const available = screen.getAllByRole('button', { name: /^예매 가능 좌석/ });
      expect(screen.getByText(`예매 가능 ${available.length}석`)).toBeTruthy();
      fireEvent.click(screen.getByRole('button', { name: '예매하기' }));
      expect(screen.getByRole('alert').textContent).toBe('좌석을 선택해 주세요');
      fireEvent.click(available[0]);
      expect(available[0].getAttribute('aria-pressed')).toBe('true');
      expect(screen.getByRole('status').textContent).toContain(available[0].getAttribute('aria-label')!.replace('예매 가능 좌석 ', ''));
      act(() => vi.advanceTimersByTime(20_100));
      expect(screen.getByText('기한 종료')).toBeTruthy();
    } finally {
      vi.useRealTimers();
    }
  });

  it('보안문자_입력과제출_값전달후초기화', () => {
    // Given
    const submit = vi.fn();
    const { rerender } = render(<CaptchaPanel code="ABCDEF" seedMode onSubmit={submit} />);
    // When
    fireEvent.change(screen.getByLabelText('보안문자 입력'), { target: { value: 'abcdef' } });
    fireEvent.click(screen.getByText('입력 완료'));
    // Then
    expect(submit).toHaveBeenCalledWith('abcdef');
    expect((screen.getByLabelText('보안문자 입력') as HTMLInputElement).value).toBe('');
    expect(screen.getByTestId('practice-captcha').dataset.code).toBe('ABCDEF');
    rerender(<CaptchaPanel code="GHIJKL" seedMode={false} onSubmit={submit} />);
    expect(screen.getByTestId('practice-captcha').hasAttribute('data-code')).toBe(false);
  });

  it('퍼즐_이미지실패와위치입력_기본포스터로복구', () => {
    // Given
    const submit = vi.fn();
    const { rerender } = render(<PosterPuzzle target={50} seedMode poster={{ imageUrl: '/poster.png', title: '공연' }} confirmLabel="다음" onSubmit={submit} />);
    expect(screen.getByTestId('practice-puzzle-gap').dataset.position).toBe('50');
    // When
    fireEvent.change(screen.getByLabelText('퍼즐 조각 위치'), { target: { value: '48' } });
    fireEvent.click(screen.getByText('다음'));
    fireEvent.error(screen.getByAltText('공연 공연 포스터'));
    // Then
    expect(submit).toHaveBeenCalledWith(48);
    expect(screen.getByRole('img', { name: 'ARCADE LIVE 연습 포스터와 빈 칸' })).toBeTruthy();
    rerender(<PosterPuzzle target={30} seedMode={false} poster={null} confirmLabel="다음" onSubmit={submit} />);
    expect(screen.getByTestId('practice-puzzle-gap').hasAttribute('data-position')).toBe(false);
  });

  it('회차와구역_미선택및선택_확인버튼으로제출', () => {
    // Given
    const submit = vi.fn();
    const { unmount } = render(<DateSelection target={2} confirmLabel="다음" onSubmit={submit} />);
    // When / Then
    fireEvent.click(screen.getByText('다음')); expect(submit).toHaveBeenLastCalledWith(null);
    fireEvent.click(screen.getByRole('button', { name: '2회차' }));
    expect(screen.getByRole('button', { name: '2회차' }).getAttribute('aria-pressed')).toBe('true');
    fireEvent.click(screen.getByText('다음')); expect(submit).toHaveBeenLastCalledWith(2);
    unmount();
    render(<SectionSelection sections={[{ id: 'A', label: 'A', openCount: 1 }, { id: 'B', label: 'B', openCount: 0 }]} confirmLabel="다음" onSubmit={submit} />);
    fireEvent.click(screen.getByText('다음')); expect(submit).toHaveBeenLastCalledWith(null);
    expect((screen.getByText('B 잔여 0석') as HTMLButtonElement).disabled).toBe(true);
    fireEvent.click(screen.getByText('A 잔여 1석'));
    expect(screen.getByText('A 잔여 1석').getAttribute('aria-pressed')).toBe('true');
    fireEvent.click(screen.getByText('다음')); expect(submit).toHaveBeenLastCalledWith('A');
  });

  it('기본좌석_표본과구역필터_전역인덱스로선택', () => {
    // Given
    const submit = vi.fn();
    const props = { venue: VENUES[0], totalSeats: 6000, openSeats: [0, 5999], seats: null, selectedSection: null, onSubmit: submit };
    const { rerender, container } = render(<SeatSelection {...props} />);
    expect(container.querySelectorAll(".practice-seat")).toHaveLength(6000);
    // When / Then
    fireEvent.click(screen.getByText('예매하기')); expect(submit).toHaveBeenLastCalledWith(null);
    const buttons = screen.getAllByRole('button', { name: /예매 가능 좌석/ });
    expect(buttons).toHaveLength(2);
    fireEvent.click(buttons[1]);
    expect(buttons[1].getAttribute('aria-pressed')).toBe('true');
    fireEvent.click(screen.getByText('예매하기')); expect(submit).toHaveBeenLastCalledWith(5999);
    rerender(<SeatSelection {...props} selectedSection="FLOOR" />);
    expect(screen.queryByRole('region', { name: '2층' })).toBeNull();
    rerender(<SeatSelection {...props} totalSeats={10} openSeats={[0]} />);
    expect(screen.getAllByRole('button', { name: /예매 가능 좌석/ })).toHaveLength(1);
  });

  it('실제좌석_표본과열구역_판매좌석숨기고열린좌석유지', () => {
    // Given
    const seats = Array.from({ length: MAX_OVERVIEW_SEATS + 3 }, (_, index) => ({ id: index, section: index === 0 ? 'B' : 'A', row: index % 2 ? '1' : '2', number: index + 1, grade: 'VIP' as const }));
    const select = vi.fn();
    const { rerender, unmount } = render(<SourceSeatMap seats={seats} openSeats={[0, seats.length - 1]} selectedSeat={null} selectedSection={null} onSelect={select} />);
    // When / Then
    expect(screen.getAllByTestId('practice-source-seat')).toHaveLength(MAX_OVERVIEW_SEATS + 1);
    const button = screen.getAllByRole('button')[1]; fireEvent.click(button);
    expect(select).toHaveBeenCalledWith(seats.length - 1);
    rerender(<SourceSeatMap seats={seats} openSeats={[0]} selectedSeat={0} selectedSection="B" onSelect={select} />);
    expect(screen.getAllByTestId('practice-source-seat')).toHaveLength(1);
    expect(screen.getByRole('button').getAttribute('aria-pressed')).toBe('true');
    unmount();
    render(<SeatSelection venue={VENUES[0]} totalSeats={1} openSeats={[0]} seats={[seats[0]]} selectedSection={null} onSubmit={select} />);
    fireEvent.click(screen.getByRole('button', { name: /예매 가능 좌석/ }));
    fireEvent.click(screen.getByText('예매하기')); expect(select).toHaveBeenLastCalledWith(0);
  });

  it('종료모달_기록유무_표시와재시작및닫기방지', () => {
    // Given
    const restart = vi.fn(); const choose = vi.fn();
    const { rerender, unmount } = render(<GameOverDialog round={1} flowLabel="연습, 기본 연습 흐름" history={[]} best={undefined} newRecord={false} onRestart={restart} onChooseVenue={choose} />);
    expect(screen.getByRole('dialog')).toBeTruthy();
    expect(screen.getByText('0라운드, 0.00초')).toBeTruthy();
    expect(screen.queryByRole('table', { name: '라운드별 기록' })).toBeNull();
    // When / Then
    const cancel = new Event('cancel', { cancelable: true }); fireEvent(screen.getByRole('dialog'), cancel);
    expect(cancel.defaultPrevented).toBe(true);
    fireEvent.click(screen.getByText('다시 하기')); expect(restart).toHaveBeenCalledOnce();
    fireEvent.click(screen.getByText('공연장 바꾸기')); expect(choose).toHaveBeenCalledOnce();
    rerender(<GameOverDialog round={2} flowLabel="연습, 기본 연습 흐름" history={[times]} best={{ round: 1, totalMs: 1500 }} newRecord onRestart={restart} onChooseVenue={choose}><p>등록 영역</p></GameOverDialog>);
    expect(screen.getByText('NEW BEST')).toBeTruthy();
    expect(screen.getByRole('table', { name: '라운드별 기록' })).toBeTruthy();
    expect(screen.getByText('등록 영역')).toBeTruthy();
    unmount(); expect(HTMLDialogElement.prototype.close).toHaveBeenCalledOnce();
  });

  it('구간시간_선택단계유무_포맷과행표시', () => {
    // Given / When
    const { rerender } = render(<RoundTimeTable times={times} />);
    // Then
    expect(screen.getByText('회차 선택')).toBeTruthy(); expect(screen.getByText('구역 선택')).toBeTruthy();
    expect(formatTime(1234)).toBe('1.23초');
    rerender(<RoundTimeTable times={{ ...times, dateMs: 0, sectionMs: 0 }} />);
    expect(screen.queryByText('회차 선택')).toBeNull(); expect(screen.queryByText('구역 선택')).toBeNull();
  });
});

describe('PRAC-08·15·16 서버 패널', () => {
  it('조회_로딩오류빈결과와기록_각상태표시', () => {
    const loading = { loading: true, error: '' };
    const ready = { loading: false, error: '' };
    const stored = {
      'practice:basic:kspo-dome': { round: 2, totalMs: 100 },
      'challenge:nol:all': { round: 3, totalMs: 200 },
      'other:unknown:unknown': { round: 1, totalMs: 300 },
    };
    const views = render(<>
      <PracticeRanking scope={request} ranking={{ ...loading, data: null }} />
      <PracticeServerRecords records={{ ...loading, data: {} }} />
    </>);
    expect(screen.getByText('랭킹을 불러오는 중')).toBeTruthy();
    expect(screen.getByText('내 기록을 불러오는 중')).toBeTruthy();
    views.rerender(<>
      <PracticeRanking scope={request} ranking={{ ...ready, error: '랭킹 실패', data: null }} />
      <PracticeServerRecords records={{ ...ready, error: '기록 실패', data: {} }} />
    </>);
    expect(screen.getByText('랭킹 실패')).toBeTruthy();
    expect(screen.getByText('기록 실패')).toBeTruthy();
    views.rerender(<>
      <PracticeRanking scope={request} ranking={{ ...ready, data: null }} />
      <PracticeServerRecords records={{ ...ready, data: {} }} />
    </>);
    expect(screen.getByText('등록된 기록이 없습니다.')).toBeTruthy();
    expect(screen.getByText('등록된 내 기록이 없습니다.')).toBeTruthy();
    const ranking = { ...request, period: 'ALL' as const, generatedAt: '', items: [
      { rank: 1, nickname: '플레이어', reachedRound: 3, totalMs: 200 },
    ] };
    views.rerender(<>
      <PracticeRanking scope={request} ranking={{ ...ready, data: ranking }} />
      <PracticeServerRecords records={{ ...ready, data: stored }} />
    </>);
    expect(screen.getByRole('cell', { name: '플레이어' })).toBeTruthy();
    expect(screen.getByRole('rowheader', { name: '연습, 기본 연습, KSPO DOME' })).toBeTruthy();
    expect(screen.getByRole('rowheader', { name: '챌린지, NOL티켓, 전체 공연장' })).toBeTruthy();
    expect(screen.getByRole('rowheader', { name: '연습, unknown, unknown' })).toBeTruthy();
  });

  it('등록_일치여부와상태_버튼과재시도제어', () => {
    // Given
    const register = vi.fn();
    const { rerender, unmount } = render(<PracticeRegistration request={null} authenticated={false} state={idle} onRegister={register} />);
    expect((screen.getByRole('button') as HTMLButtonElement).disabled).toBe(true);
    expect(screen.getByText('등록 가능한 완료 기록이 없습니다.')).toBeTruthy();
    // When / Then
    rerender(<PracticeRegistration request={request} authenticated={false} state={idle} onRegister={register} />);
    fireEvent.click(screen.getByText('랭킹 등록하기')); expect(register).toHaveBeenCalledOnce();
    rerender(<PracticeRegistration request={request} authenticated state={idle} onRegister={register} />);
    expect(screen.getByText('랭킹 등록')).toBeTruthy();
    rerender(<PracticeRegistration request={request} authenticated state={{ status: 'uploading', request, ownerId: 1 }} onRegister={register} />);
    expect((screen.getByText('등록 중') as HTMLButtonElement).disabled).toBe(true);
    expect(screen.getByRole('status').textContent).toBe('랭킹 등록 중');
    rerender(<PracticeRegistration request={request} authenticated state={{ status: 'success', request, ownerId: 1 }} onRegister={register} />);
    expect((screen.getByText('등록 완료') as HTMLButtonElement).disabled).toBe(true);
    rerender(<PracticeRegistration request={request} authenticated state={{ status: 'success', request: { ...request, totalMs: 200 }, ownerId: 1 }} onRegister={register} />);
    expect((screen.getByText('랭킹 등록') as HTMLButtonElement).disabled).toBe(false);
    unmount();
    const feedback = render(<UploadFeedback state={{ status: 'error', request, ownerId: 1 }} onRetry={register} />);
    fireEvent.click(screen.getByText('등록 다시 시도')); expect(register).toHaveBeenCalledTimes(2);
    feedback.rerender(<UploadFeedback state={{ status: 'error', request, ownerId: 1 }} />);
    expect(screen.queryByText('등록 다시 시도')).toBeNull(); expect(screen.getByRole('alert')).toBeTruthy();
    feedback.rerender(<UploadFeedback state={idle} />); expect(feedback.container.textContent).toBe('');
  });
});
