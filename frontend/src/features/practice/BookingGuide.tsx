import { QueueDisplay } from '../ticket/TicketUI';
import { useEffect, useRef, useState } from 'react';
import { concerts } from './concertExamples';
import accountMenu from './nol-account-menu.png';
import verifyAction from './nol-verify-action.png';
import myMenu from './nol-my-menu.png';
import './bookingGuide.css';

function guideSteps(concert: typeof concerts[number]) {
  const nol = concert.id === 'nol';
  if (concert.id === 'yes24' || concert.id === 'link') {
    const guide = { source: concert.source + ' 공연 공지', url: concert.link };
    return [
      { ...guide, title: '예매할 계정으로 로그인했나요?', description: concert.source + '에서 예매자 이름과 연락처를 확인하세요. 이 공연은 과거 공지를 바탕으로 연습해요.', visual: 'account' },
      { ...guide, title: '인증 기한을 확인했나요?', description: concert.prepare, visual: 'membership' },
      { ...guide, title: '공연별 유의사항을 확인했나요?', description: concert.entry, visual: 'delivery' },
      { ...guide, title: '예매창이 열릴 수 있나요?', description: '새 창으로 열리는 경우 이용할 사이트의 팝업 설정을 확인하세요. 모바일에서는 앱으로 돌아오는 경로도 살펴보세요.', visual: 'popup' },
      { ...guide, title: '순번이 보이면 기다려 주세요', description: '창을 닫거나 다시 불러오기 전에 화면의 안내를 확인하세요. 아래 순서와 시간은 연습용이에요.', visual: 'queue' },
    ] as const;
  }
  return [
    {
      title: nol ? '본인인증은 아직 유효한가요?' : '예매할 계정이 본인 명의인가요?',
      description: nol
        ? 'NOL에서 마이 → 상단 닉네임 → 본인인증을 열어 인증일을 확인하세요. 인증은 1년간 유효해요. 만료됐다면 공연 상세의 ‘인증 후 예매하기’에서도 다시 인증할 수 있어요.'
        : '멜론티켓에 로그인하고 회원 정보에서 이름과 연락처를 확인하세요. 공연 공지에서 본인인증이 필요한지도 살펴보세요.',
      source: nol ? 'NOL 본인인증 안내' : '멜론티켓 회원 정보 안내',
      url: nol ? 'https://board.yanolja.com/faq/content/index.html?id=675' : 'https://ticket.melon.com/csoon/detail.htm?csoonId=6936',
      visual: nol ? 'profile' : 'account',
    },
    {
      title: '선예매 인증까지 마쳤나요?',
      description: nol
        ? 'XIA 공연은 위버스에서 따로 신청할 필요가 없었어요. 공연 페이지에서 정해진 기간에 멤버십을 인증하고, 예매자와 관람자, 멤버십 명의가 모두 같은지 확인하세요.'
        : 'NCT WISH 공연은 인증한 국문 또는 글로벌 페이지에서만 선예매할 수 있어요. 계정을 다시 연결할 수 없으니 인증 전에 위버스 계정을 한 번 더 확인하세요.',
      source: '공연 공지 원문',
      url: concert.link,
      visual: 'membership',
    },
    {
      title: '티켓은 어떻게 받으세요?',
      description: '실물 배송이라면 주소와 수령인, 연락처를 확인하세요. 이사했다면 배송지 변경 마감일도 살펴보세요. 현장 수령이라면 공지에 적힌 신분증과 예매 확인서를 준비하세요.',
      source: nol ? concert.evidenceName : '티켓 수령 안내',
      url: nol ? concert.evidence : 'https://ticket.melon.com/performance/index.htm?prodId=210858',
      visual: 'delivery',
    },
    {
      title: '예매창이 열릴 수 있나요?',
      description: 'PC에서 새 창으로 예매하는 공연이라면 주소창 옆 사이트 설정을 열어 보세요. 팝업이 차단돼 있다면 이용할 예매처에만 허용해 주세요.',
      source: '이용 후기',
      url: concert.review,
      visual: 'popup',
    },
    {
      title: '대기 중에 새로고침해도 될까요?',
      description: '대기번호가 뜨면 새로고침이나 뒤로 가기를 피하고 대기창 안내를 따라 주세요.',
      source: nol ? '이용 후기' : concert.evidenceName,
      url: nol ? concert.review : concert.evidence,
      visual: 'queue',
    },
  ] as const;
}

type Visual = ReturnType<typeof guideSteps>[number]['visual'];

function Illustration({ visual, concert }: { visual: Visual; concert: typeof concerts[number] }) {
  const { artist } = concert;
  if (visual === 'queue') {
    return (
      <figure className="my-4 rounded-xl border border-slate-200 p-3">
        <div aria-hidden="true"><QueueDisplay flow={concert.id} position={128} behind={357} progress={64} seconds={12} /></div>
        <figcaption className="mt-2 text-center text-xs text-slate-500">{concert.site} 대기 화면 예시</figcaption>
      </figure>
    );
  }
  if (visual === 'profile') {
    return (
      <figure className="guide-art">
        <div className="relative w-full max-w-[330px] overflow-hidden rounded-xl shadow-sm">
          <img src={myMenu} alt="NOL 공개 마이페이지 상단 메뉴에서 맨 왼쪽 마이를 선택하세요" className="block w-full" />
          <span className="guide-marker absolute inset-y-[12%] left-[2%] w-[21%] rounded-xl border-2 border-[var(--brand)]" />
        </div>
        <figcaption className="text-xs text-slate-600">
          <a href="https://nol.yanolja.com/member/mypage" target="_blank" rel="noreferrer" className="underline underline-offset-4">
            NOL 마이페이지
          </a> 상단 메뉴 캡처
        </figcaption>
      </figure>
    );
  }
  return (
    <div className="guide-art" aria-hidden="true">
      <div className="guide-sample">
        {visual === 'account' && <><span className="guide-icon">MY</span>회원 정보<span>내 정보 확인 →</span></>}
        {visual === 'membership' && <><b>{artist}</b><span className="guide-dots" />멤버십 <span>인증 ✓</span></>}
        {visual === 'delivery' && <><span className="guide-icon">⌂</span>배송지<span>주소 확인 →</span></>}
        {visual === 'popup' && <>팝업 및 리디렉션<span>허용</span><i className="guide-switch" /></>}

      </div>
      <span className="text-xs text-slate-600">이해를 돕기 위한 예시</span>
    </div>
  );
}

export default function BookingGuide({ site, playing }: { site: number; playing: boolean }) {
  const concert = concerts[site];
  const [index, setIndex] = useState(0);
  const [back, setBack] = useState(false);
  const dialog = useRef<HTMLDialogElement>(null);
  const steps = guideSteps(concert);
  const step = steps[index];
  const last = index === steps.length - 1;

  useEffect(() => {
    const element = dialog.current!;
    element.showModal();
    return () => element.close();
  }, []);

  function move(to: number) {
    setBack(to < index);
    setIndex(to);
  }

  return (
    <>
      <button type="button" disabled={playing} onClick={() => {
        setIndex(0);
        setBack(false);
        dialog.current!.showModal();
      }} className="min-h-11 rounded-lg border border-current bg-white px-4 text-sm font-bold text-[var(--brand)] disabled:opacity-50">
        공지 다시 보기
      </button>
      <dialog ref={dialog} aria-label="예매 전 확인 사항"
        className="fixed inset-0 m-auto h-[min(39rem,92dvh)] max-h-[92dvh] w-[min(29rem,94vw)] overflow-hidden rounded-3xl bg-white p-0 text-sm text-slate-800 shadow-2xl backdrop:bg-slate-950/60 backdrop:backdrop-blur-sm open:flex open:flex-col">
        <header className="shrink-0 px-5 pt-3 sm:px-7">
          <div className="flex items-center justify-between gap-2">
            <p className="font-bold text-[var(--brand)]">{concert.site} 예매 전 안내</p>
            <span className="ml-auto text-xs font-bold text-slate-500">{index + 1} / {steps.length}</span>
            <button type="button" aria-label="공지 닫기" className="-mr-3 size-11 rounded-full text-2xl text-slate-500 focus-visible:outline-2 focus-visible:outline-[var(--brand)]"
              onClick={() => dialog.current!.close()}>×</button>
          </div>
          <progress className="guide-progress" aria-label="안내 진행률" value={index + 1} max={steps.length} />
        </header>
        <div aria-live="polite" aria-atomic="true" className="flex min-h-0 flex-1 flex-col overflow-hidden">
          <div key={index} className="guide-step min-h-0 flex-1 overflow-y-auto overscroll-contain px-5 py-5 sm:px-7"
            data-direction={back ? 'back' : 'forward'}>
            <h2 className="text-[23px] leading-tight font-extrabold tracking-tight text-slate-950 sm:text-[26px]">{step.title}</h2>
            <Illustration visual={step.visual} concert={concert} />
            <p className="text-[15px] leading-relaxed text-slate-700">{step.description}</p>
            {step.visual === 'profile' && (
              <details className="mt-3 rounded-xl bg-slate-50 px-4 text-sm">
                <summary className="cursor-pointer py-3 font-bold text-[var(--brand)]">로그인 후 화면 예시 보기</summary>
                <p className="leading-relaxed">이용 후기에 나온 두 화면이에요. 지금 보이는 메뉴와 다르면 아래 공식 안내를 따라 주세요.</p>
                <p className="mt-3 mb-1 text-xs font-bold">내 정보에서 인증 상태를 찾을 때</p>
                <img className="w-full rounded-lg" src={accountMenu} alt="내 정보의 인증 정보 메뉴" />
                <p className="mt-3 mb-1 text-xs font-bold">기본 정보에서 재인증이 필요할 때</p>
                <img className="w-full rounded-lg" src={verifyAction} alt="기본 정보의 본인인증으로 정보수정 버튼" />
                <p className="py-3 text-xs text-slate-600">화면 출처　<a href="https://azure-star.tistory.com/2481"
                  className="underline underline-offset-4" target="_blank" rel="noreferrer">별따러가세 이용 후기</a></p>
              </details>
            )}
            {last && <p className="mt-3 text-sm leading-relaxed text-slate-600">{concert.advice}</p>}
            {index === 0 && <ul className="mt-3 text-sm text-slate-600"><li>{concert.tip}</li></ul>}
            <a href={step.url} target="_blank" rel="noreferrer"
              className="mt-2 inline-block py-2 font-bold text-[var(--brand)] underline underline-offset-4">{step.source}</a>
            {last && step.url !== concert.review && (
              <a className="ml-4 inline-block py-2 font-bold text-[var(--brand)] underline underline-offset-4"
                href={concert.review} target="_blank" rel="noreferrer">이용 후기</a>
            )}
          </div>
        </div>
        <footer className="shrink-0 border-t border-slate-100 px-5 pt-3 pb-5 sm:px-7 sm:pb-7">
          <div className="flex gap-2">
            {index > 0 && <button type="button" className="min-h-12 w-1/4 rounded-xl bg-slate-100 font-bold" onClick={() => move(index - 1)}>이전</button>}
            <button type="button" className="min-h-12 flex-1 rounded-xl bg-[var(--brand)] text-base font-bold text-white"
              onClick={() => last ? dialog.current!.close() : move(index + 1)}>
              확인했어요
            </button>
          </div>
        </footer>
      </dialog>
    </>
  );
}
