import { act, cleanup, fireEvent, render, screen, waitFor, within } from '@testing-library/react';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { MemoryRouter, Route, Routes, useLocation } from 'react-router-dom';
import Practice from './Practice';
import { usePracticeGame } from '../features/practice/usePracticeGame';
import { usePracticeContent } from '../features/practice/usePracticeContent';
import { usePracticeBackend } from '../features/practice/usePracticeBackend';
import { clearContinuation, readContinuation, saveContinuation } from '../features/practice/practiceContinuation';
import type { PracticePhase } from '../features/practice/usePracticeGame';
import { apiClient } from '../api/axios';
import { useAuthStore } from '../store/authStore';

vi.mock('../features/practice/usePracticeGame', async (original) => ({ ...await original<typeof import('../features/practice/usePracticeGame')>(), usePracticeGame: vi.fn() }));
vi.mock('../features/practice/usePracticeContent', () => ({ usePracticeContent: vi.fn() }));
vi.mock('../features/practice/usePracticeBackend', () => ({ usePracticeBackend: vi.fn() }));
vi.mock('../api/axios', () => ({ apiClient: { get: vi.fn(), post: vi.fn() } }));
vi.mock('../features/practice/practiceContinuation', async (original) => {
  const actual = await original<typeof import('../features/practice/practiceContinuation')>();
  return { ...actual, clearContinuation: vi.fn(), readContinuation: vi.fn(), saveContinuation: vi.fn() };
});
let controller: ReturnType<typeof usePracticeGame>;
let backend: ReturnType<typeof usePracticeBackend>;
const scope = { mode: 'practice' as const, siteId: 'basic' as const, venueId: 'kspo-dome' as const };
const times = { dateMs: 100, captchaMs: 200, puzzleMs: 300, sectionMs: 100, seatMs: 100, totalMs: 800 };
function Destination() { const location = useLocation(); return <pre data-testid="destination">{JSON.stringify({ path: location.pathname, state: location.state })}</pre>; }
function Location() { const location = useLocation(); return <span data-testid="search">{location.search}</span>; }
function practiceRoute(path: string) { return <MemoryRouter initialEntries={[path]}><Location /><Routes><Route path="/practice" element={<Practice />} /><Route path="/login" element={<Destination />} /></Routes></MemoryRouter>; }
function show(path = '/practice?seed=42') { return render(practiceRoute(path)); }
function setPhase(phase: PracticePhase) { controller.game.phase = phase; }
beforeEach(() => {
  vi.resetAllMocks();
  localStorage.clear();
  Object.defineProperty(HTMLDialogElement.prototype, 'showModal', { configurable: true, value: vi.fn() });
  Object.defineProperty(HTMLDialogElement.prototype, 'close', { configurable: true, value: vi.fn() });
  vi.spyOn(HTMLDialogElement.prototype, 'showModal').mockImplementation(function (this: HTMLDialogElement) { this.open = true; });
  vi.spyOn(HTMLDialogElement.prototype, 'close').mockImplementation(() => {});
  vi.mocked(clearContinuation).mockReturnValue(true); vi.mocked(saveContinuation).mockReturnValue(true);
  controller = {
    game: { phase: 'READY', mode: 'practice', venueId: 'kspo-dome', siteId: 'basic', round: 1, totalSeats: 10, captcha: 'ABCDEF', openSeats: [0], seats: null, poster: null, puzzleTarget: 50, dateTarget: 2,
      sections: [{ id: 'FLOOR', label: '플로어', openCount: 1 }], selectedSection: null, startedAt: 0, stageStartedAt: 0, elapsedMs: 0, stageTimes: {}, history: [], best: undefined, newRecord: false, message: '' },
    config: { round: 1, totalSeats: 10, timeLimitMs: 20000 },
    start: vi.fn(), submitCaptcha: vi.fn(), submitPuzzle: vi.fn(), submitDate: vi.fn(), submitSection: vi.fn(), backToSections: vi.fn(), submitSeat: vi.fn(), nextRound: vi.fn(), chooseVenue: vi.fn(),
  };
  backend = { ranking: { key: '', loading: false, data: null, error: '' }, records: { ownerId: null, loading: false, data: {}, error: '' }, uploadState: { status: 'idle', request: null, ownerId: null }, upload: vi.fn(async () => {}), userId: null, registeredKey: null };
  vi.mocked(usePracticeGame).mockImplementation(() => controller);
  vi.mocked(usePracticeBackend).mockImplementation(() => backend);
  vi.mocked(usePracticeContent).mockReturnValue({ venueId: 'kspo-dome', challenge: false, loading: false, content: { seats: null, posters: [] }, byVenue: {}, message: '' });
});
afterEach(cleanup);

describe('UIR-PT-02 challenge result points', () => {
  const user = { id: 1, name: 'Tester', email: 'tester@example.com', role: 'USER' as const, createdAt: '' };

  async function showChallengeGameOver(pointsGranted: number, challengeGranted: number, waitForPoints?: Promise<void>) {
    const actual = await vi.importActual<typeof import('../features/practice/usePracticeBackend')>('../features/practice/usePracticeBackend');
    vi.mocked(usePracticeBackend).mockImplementation(actual.usePracticeBackend);
    useAuthStore.setState({ accessToken: 'test-session', user });
    setPhase('GAME_OVER');
    controller.game.mode = 'challenge';
    controller.game.history = [times];
    controller.game.best = { round: 1, totalMs: 800 };
    vi.mocked(apiClient.get).mockImplementation(async (url) => {
      if (url === '/api/points/me') {
        await waitForPoints;
        return { status: 200, data: { success: true, data: {
          balance: 1240, today: { challengeGranted, challengeCap: 300, personalPaidRounds: 2, personalCap: 5 },
        }, message: null } };
      }
      return { status: 200, data: { success: true, data: url === '/api/practice/ranking' ? { items: [] } : {}, message: null } };
    });
    vi.mocked(apiClient.post).mockResolvedValue({
      status: 201, data: { success: true, data: { id: 42, bestUpdated: false, pointsGranted }, message: null },
    });
    const view = show();
    return { dialog: within(screen.getByRole('dialog')), rerender: () => view.rerender(practiceRoute('/practice?seed=42')) };
  }

  afterEach(() => useAuthStore.getState().clearAuth());

  it('shows the saved challenge grant and refreshed daily total at game over', async () => {
    let releasePoints!: () => void;
    const pendingPoints = new Promise<void>((resolve) => { releasePoints = resolve; });
    const { dialog } = await showChallengeGameOver(10, 290, pendingPoints);
    expect(apiClient.post).not.toHaveBeenCalled();
    expect(apiClient.get).not.toHaveBeenCalledWith('/api/points/me');
    fireEvent.click(dialog.getByRole('button', { name: '랭킹 등록' }));

    expect(await dialog.findByText('획득 포인트 10P')).toBeTruthy();
    expect(dialog.getByText('오늘 챌린지 포인트를 불러오는 중')).toBeTruthy();
    releasePoints();
    expect(await dialog.findByText('오늘 챌린지 290P / 300P')).toBeTruthy();
    expect(apiClient.post).toHaveBeenCalledWith('/api/practice/results', {
      mode: 'challenge', siteId: 'basic', venueId: null, reachedRound: 1, totalMs: 800,
      submissionId: expect.any(String),
    });
    expect(apiClient.get).toHaveBeenCalledWith('/api/points/me');
    const pointsRequest = vi.mocked(apiClient.get).mock.calls.findIndex(([url]) => url === '/api/points/me');
    expect(vi.mocked(apiClient.post).mock.invocationCallOrder[0]).toBeLessThan(vi.mocked(apiClient.get).mock.invocationCallOrder[pointsRequest]);
  });

  it('GCTX-05 showsPendingAwardAndThenTheSettledAmount', async () => {
    const { dialog } = await showChallengeGameOver(10, 290);
    let settle!: () => void;
    const settlement = new Promise<void>((resolve) => { settle = resolve; });
    vi.mocked(apiClient.post).mockResolvedValue({
      status: 201, data: { success: true, data: { id: 42, bestUpdated: false, pointsStatus: 'PENDING' }, message: null },
    });
    const get = vi.mocked(apiClient.get);
    const respond = get.getMockImplementation()!;
    get.mockImplementation(async (url, config) => {
      if (url !== '/api/practice/results') return respond(url, config);
      await settlement;
      return { data: { data: { pointsStatus: 'SETTLED', pointsGranted: 10 } } };
    });

    await act(async () => fireEvent.click(dialog.getByRole('button', { name: '랭킹 등록' })));
    expect(await dialog.findByText('포인트 지급 처리 중')).toBeTruthy();
    expect((dialog.getByRole('button', { name: '등록 완료' }) as HTMLButtonElement).disabled).toBe(true);
    await waitFor(() => expect(get).toHaveBeenCalledWith('/api/practice/results', { params: { resultId: 42 } }));
    expect(get).not.toHaveBeenCalledWith('/api/points/me');

    await act(async () => settle());
    expect(await dialog.findByText('획득 포인트 10P')).toBeTruthy();
    expect(await dialog.findByText('오늘 챌린지 290P / 300P')).toBeTruthy();
    expect(dialog.queryByText('포인트 지급 처리 중')).toBeNull();
  });

  it('shows zero earned points when the challenge cap is exhausted', async () => {
    const { dialog } = await showChallengeGameOver(0, 300);
    fireEvent.click(dialog.getByRole('button', { name: '랭킹 등록' }));

    expect(await dialog.findByText('획득 포인트 0P')).toBeTruthy();
    expect(await dialog.findByText('오늘 챌린지 300P / 300P')).toBeTruthy();
  });

  it('keeps a saved award visible when the daily points lookup fails', async () => {
    const { dialog } = await showChallengeGameOver(10, 290);
    const get = vi.mocked(apiClient.get);
    const respond = get.getMockImplementation()!;
    get.mockImplementation((url, config) => url === '/api/points/me' ? Promise.reject(new Error('Points unavailable')) : respond(url, config));
    fireEvent.click(dialog.getByRole('button', { name: '랭킹 등록' }));

    expect(await dialog.findByText('획득 포인트 10P')).toBeTruthy();
    expect(await dialog.findByText('오늘 챌린지 포인트를 불러오지 못했습니다.')).toBeTruthy();
    expect((dialog.getByRole('button', { name: '등록 완료' }) as HTMLButtonElement).disabled).toBe(true);
    expect(apiClient.post).toHaveBeenCalledTimes(1);
  });

  it('hides the previous award when a new best is awaiting registration', async () => {
    const { dialog, rerender } = await showChallengeGameOver(10, 290);
    fireEvent.click(dialog.getByRole('button', { name: '랭킹 등록' }));
    await dialog.findByText('획득 포인트 10P');

    controller.game.best = { round: 2, totalMs: 1600 };
    rerender();
    expect(dialog.getByRole('button', { name: '랭킹 등록' })).toBeTruthy();
    expect(dialog.queryByText('획득 포인트 10P')).toBeNull();
  });
});

describe('PRAC-01~18 페이지 연결과 로그인 복귀', () => {
  it.each([['?seed=42', 42], ['', undefined], ['?seed=', undefined], ['?seed=bad', undefined]])('seed_%s_유효숫자만사용', (query, seed) => {
    // Given / When
    show(`/practice${query}`);
    // Then
    expect(usePracticeGame).toHaveBeenCalledWith(seed);
    expect(screen.getByText('실전 연습용이며 실제 예매가 되지 않습니다.')).toBeTruthy();
  });

  it('설정_모드공연장흐름변경_시작조건전달', () => {
    // Given
    show();
    // When
    fireEvent.click(screen.getByText('고척스카이돔')); fireEvent.click(screen.getByText('NOL티켓')); fireEvent.click(screen.getByText('익명으로 시작'));
    // Then
    expect(controller.start).toHaveBeenLastCalledWith(expect.objectContaining({ venueId: 'gocheok-skydome', siteId: 'nol', mode: 'practice' }));
    fireEvent.click(screen.getByText('챌린지 모드'));
    expect(screen.getByLabelText('챌린지 공연장 변화')).toBeTruthy();
    expect(usePracticeBackend).toHaveBeenLastCalledWith({ mode: 'challenge', siteId: 'nol', venueId: null });
    fireEvent.click(screen.getByText('익명으로 시작'));
    expect(controller.start).toHaveBeenLastCalledWith(expect.objectContaining({ venueId: 'olympic-hall', mode: 'challenge' }));
    fireEvent.click(screen.getByText('연습 모드'));
    expect(screen.getByRole('group', { name: '공연장' })).toBeTruthy();
  });

  it('콘텐츠_로딩과실패안내_준비전시작방지', () => {
    // Given
    const content = vi.mocked(usePracticeContent).getMockImplementation()!('kspo-dome');
    vi.mocked(usePracticeContent).mockReturnValue({ ...content, loading: true });
    const view = show();
    // When / Then
    expect((screen.getByText('익명으로 시작') as HTMLButtonElement).disabled).toBe(true);
    expect(screen.getByRole('status').textContent).toBe('연습 콘텐츠를 불러오는 중');
    vi.mocked(usePracticeContent).mockReturnValue({ ...content, message: '기본 콘텐츠 사용' });
    view.rerender(<MemoryRouter><Practice /></MemoryRouter>);
    expect(screen.getByRole('status').textContent).toBe('기본 콘텐츠 사용');
  });

  it('시작_익명랭킹선택_쿼리보존하여로그인', () => {
    // Given / When
    show(); fireEvent.click(screen.getByText('랭킹 등록하기'));
    // Then
    expect(saveContinuation).toHaveBeenCalledWith(expect.objectContaining({ kind: 'start', scope }));
    const destination = JSON.parse(screen.getByTestId('destination').textContent!);
    expect(destination.path).toBe('/login');
    expect(destination.state.from).toEqual({ pathname: '/practice', search: '?seed=42&practiceResume=1' });
  });

  it('시작_로그인상태_바로게임시작', () => {
    // Given
    backend.userId = 1; show();
    // When
    fireEvent.click(screen.getByText('랭킹 등록하기'));
    // Then
    expect(controller.start).toHaveBeenCalledOnce(); expect(saveContinuation).not.toHaveBeenCalled();
  });

  it('로그인복귀_저장실패_오류표시와화면유지', () => {
    // Given
    vi.mocked(saveContinuation).mockReturnValue(false); show();
    // When
    fireEvent.click(screen.getByText('랭킹 등록하기'));
    // Then
    expect(screen.getByRole('alert').textContent).toContain('보관하지 못했습니다');
    expect(screen.queryByTestId('destination')).toBeNull();
  });

  it.each(['DATE_SELECT', 'CAPTCHA', 'POSTER_PUZZLE', 'SECTION_SELECT', 'SEAT_SELECT'] as const)('플레이_%s_입력콜백연결', (phase) => {
    // Given
    setPhase(phase); controller.game.siteId = 'nol'; controller.game.message = '다시 확인'; show();
    // When / Then
    expect(screen.getByRole('timer').textContent).toBe('20.00초');
    expect(screen.getByRole('alert').textContent).toBe('다시 확인');
    if (phase === 'DATE_SELECT') { fireEvent.click(screen.getByText('다음')); expect(controller.submitDate).toHaveBeenCalledWith(null); }
    if (phase === 'CAPTCHA') { fireEvent.click(screen.getByText('입력 완료')); expect(controller.submitCaptcha).toHaveBeenCalledWith(''); }
    if (phase === 'POSTER_PUZZLE') { fireEvent.click(screen.getByText('다음')); expect(controller.submitPuzzle).toHaveBeenCalledWith(0); }
    if (phase === 'SECTION_SELECT') { fireEvent.click(screen.getByText('다음')); expect(controller.submitSection).toHaveBeenCalledWith(null); }
    if (phase === 'SEAT_SELECT') { fireEvent.click(screen.getByText('예매하기')); expect(controller.submitSeat).toHaveBeenCalledWith(null); }
  });

  it('라운드성공_구간기록_다음라운드호출', () => {
    // Given
    setPhase('ROUND_CLEAR'); controller.game.history = [times]; show();
    // When
    fireEvent.click(screen.getByText('다음 라운드'));
    // Then
    expect(screen.getByText('라운드 1 성공')).toBeTruthy(); expect(controller.nextRound).toHaveBeenCalledOnce();
  });

  it.each([false, true])('게임종료_인증%s_최고기록등록과재시작', (authenticated) => {
    // Given
    setPhase('GAME_OVER'); controller.game.history = [times]; controller.game.best = { round: 1, totalMs: 800 }; controller.game.message = '숨길 오류'; backend.userId = authenticated ? 1 : null; show();
    // When
    fireEvent.click(screen.getByText(authenticated ? '랭킹 등록' : '랭킹 등록하기'));
    // Then
    if (authenticated) {
      expect(backend.upload).toHaveBeenCalledWith({ ...scope, reachedRound: 1, totalMs: 800 });
      fireEvent.click(screen.getByText('다시 하기')); expect(controller.start).toHaveBeenCalledWith(scope);
      fireEvent.click(screen.getByText('공연장 바꾸기')); expect(controller.chooseVenue).toHaveBeenCalledOnce();
    } else expect(saveContinuation).toHaveBeenCalledWith(expect.objectContaining({ kind: 'upload', record: { round: 1, totalMs: 800 } }));
    expect(screen.queryByText('숨길 오류')).toBeNull();
  });

  it('게임종료_완료기록없음_등록비활성', () => {
    // Given / When
    setPhase('GAME_OVER'); show();
    // Then
    expect((screen.getByText('랭킹 등록하기') as HTMLButtonElement).disabled).toBe(true);
    expect(backend.upload).not.toHaveBeenCalled();
  });

  it.each(['start', 'upload'] as const)('로그인복귀_%s_한번소비하고쿼리제거', (kind) => {
    // Given
    backend.userId = 1;
    vi.mocked(readContinuation).mockReturnValue(kind === 'start' ? { kind, scope, issuedAt: Date.now() } : { kind, scope, record: { round: 2, totalMs: 1000 }, issuedAt: Date.now() });
    // When
    show('/practice?seed=42&practiceResume=1');
    // Then
    expect(clearContinuation).toHaveBeenCalledOnce();
    expect(screen.getByTestId('search').textContent).toBe('?seed=42');
    if (kind === 'start') expect(controller.start).toHaveBeenCalledOnce();
    else expect(backend.upload).toHaveBeenCalledWith({ ...scope, reachedRound: 2, totalMs: 1000 });
  });

  it('로그인복귀_소비실패_오류표시하고실행보류', () => {
    // Given
    backend.userId = 1; vi.mocked(readContinuation).mockReturnValue({ kind: 'start', scope, issuedAt: Date.now() }); vi.mocked(clearContinuation).mockReturnValue(false);
    // When
    show('/practice?practiceResume=1');
    // Then
    expect(screen.getByRole('alert').textContent).toContain('완료하지 못했습니다');
    expect(controller.start).not.toHaveBeenCalled();
  });

  it('챌린지복귀_로드대기와미인증_시작보류후조건복원', () => {
    // Given
    vi.mocked(readContinuation).mockReturnValue({ kind: 'start', scope: { mode: 'challenge', siteId: 'nol', venueId: null }, issuedAt: Date.now() });
    const content = vi.mocked(usePracticeContent).getMockImplementation()!('kspo-dome');
    vi.mocked(usePracticeContent).mockReturnValue({ ...content, loading: true });
    const view = show('/practice?practiceResume=1');
    expect(controller.start).not.toHaveBeenCalled();
    // When / Then
    backend.userId = 1;
    view.rerender(<MemoryRouter initialEntries={['/practice?practiceResume=1']}><Practice /></MemoryRouter>);
    expect(controller.start).not.toHaveBeenCalled();
    vi.mocked(usePracticeContent).mockReturnValue({ ...content, loading: false });
    view.rerender(<MemoryRouter><Practice /></MemoryRouter>);
    expect(controller.start).toHaveBeenCalledWith(expect.objectContaining({ mode: 'challenge', siteId: 'nol', venueId: 'olympic-hall' }));
  });

  it('복귀업로드_허용범위초과_제출하지않고오류재시도연결', async () => {
    // Given
    backend.userId = 1; vi.mocked(readContinuation).mockReturnValue({ kind: 'upload', scope, record: { round: 100000, totalMs: 0 }, issuedAt: Date.now() });
    backend.uploadState = { status: 'error', request: { ...scope, reachedRound: 1, totalMs: 100 }, ownerId: 1 };
    // When
    show('/practice?practiceResume=1');
    expect(backend.upload).not.toHaveBeenCalled();
    await act(async () => fireEvent.click(screen.getByText('등록 다시 시도')));
    // Then
    expect(backend.upload).toHaveBeenCalledWith(backend.uploadState.request);
  });

  it('챌린지플레이_서버그룹_공연장없는조건', () => {
    // Given / When
    setPhase('CAPTCHA'); controller.game.mode = 'challenge'; show();
    // Then
    expect(usePracticeBackend).toHaveBeenCalledWith({ mode: 'challenge', siteId: 'basic', venueId: null });
  });
});

it('GC-03 모의 선점 설정', () => {
  const view = show();
  const toggle = screen.getByRole('checkbox', { name: /모의 선점/ }) as HTMLInputElement;
  expect(toggle.checked).toBe(false);
  fireEvent.click(toggle);
  fireEvent.click(screen.getByText('익명으로 시작'));
  expect(controller.start).toHaveBeenCalledWith(expect.objectContaining({ competition: true }));
  fireEvent.click(screen.getByText('챌린지 모드'));
  expect(screen.queryByRole('checkbox', { name: /모의 선점/ })).toBeNull();
  fireEvent.click(screen.getByText('익명으로 시작'));
  expect(vi.mocked(controller.start).mock.lastCall![0].competition).not.toBe(true);
  fireEvent.click(screen.getByText('연습 모드'));
  const option = screen.getByRole('checkbox', { name: /모의 선점/ }) as HTMLInputElement;
  if (!option.checked) fireEvent.click(option);
  fireEvent.click(screen.getByText('랭킹 등록하기'));
  expect(saveContinuation).toHaveBeenCalledWith(expect.objectContaining({ kind: 'start', competition: true, scope }));
  view.unmount();
  vi.mocked(readContinuation).mockReturnValue({ kind: 'start', competition: true, scope, issuedAt: 10 });
  backend.userId = 1;
  const resumed = show('/practice?practiceResume=1');
  expect(controller.start).toHaveBeenLastCalledWith(expect.objectContaining({ competition: true }));
  setPhase('SEAT_SELECT');
  controller.game.openSeats = [0, 1];
  resumed.rerender(practiceRoute('/practice?practiceResume=1'));
  fireEvent.click(screen.getAllByRole('button', { name: /^예매 가능 좌석 / })[0]);
  expect(screen.queryByText('선택 좌석: 없음')).toBeNull();
  controller.game.openSeats = [1];
  controller.game.message = '모의 선점';
  resumed.rerender(practiceRoute('/practice?practiceResume=1'));
  expect(screen.getByText('선택 좌석: 없음')).toBeTruthy();
  setPhase('GAME_OVER');
  resumed.rerender(practiceRoute('/practice?practiceResume=1'));
  fireEvent.click(screen.getByText('다시 하기'));
  expect(controller.start).toHaveBeenLastCalledWith({ ...scope, competition: true });
});
