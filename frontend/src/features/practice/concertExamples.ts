import type { Section } from './venueSeats';

export const concerts = [
  {
    id: 'nol' as const, site: 'nar티켓', artist: 'XIA', title: 'GRAVITY', venue: 'KSPO DOME',
    dates: ['2026.06.12 (금) 19:30', '2026.06.13 (토) 17:00', '2026.06.14 (일) 17:00'],
    vip: 165000, standard: 143000, grade: 'R', total: 4,
    prepare: '별도 위버스 참여 신청 없이 공연 페이지에서 기간 내 멤버십을 인증하세요.',
    entry: '예매자, 관람자, 멤버십 명의가 모두 같아야 합니다. 공연 당일 멤버십 선예매 입장 게이트를 확인하세요.',
    tip: '접속이 몰리기 전에 로그인 상태와 인증 완료 여부를 확인하세요.',
    link: 'https://weverse.io/kimjunsu/notice/34498?hl=ko',
    color: '#4543bc',
    source: 'NOL 티켓',
    advice: '남은 시간이 줄어들면 자동 전환 안내를 먼저 확인하세요. 회차가 맞는지 확인하고 정각에 예매하기를 누르세요.',
    evidence: 'https://ticket.interpark.com/OtherSite/Ticket/Ticket_GoodsInfo.asp?Ca=01003&GroupCode=25012592',
    evidenceName: '인증과 배송 사례',
    review: 'https://siyanote.com/blog/nol-ticket-ontime-booking-tips/',
  },
  {
    id: 'melon' as const, site: 'meron', artist: 'NCT WISH', title: 'INTO THE WISH', venue: '고척스카이돔',
    dates: ['2027.01.15 (금) 18:00', '2027.01.16 (토) 17:00'],
    vip: 220000, standard: 165000, grade: '일반', total: 2,
    prepare: '본인 명의 ID에 위버스 계정 하나를 연결하세요. 국문, 글로벌 중 인증한 페이지에서만 선예매할 수 있고 재인증은 불가합니다.',
    entry: '공연 당일까지 멤버십을 유지하세요. 종료 후 출차가 지연될 수 있어 대중교통을 권합니다.',
    tip: '좌석 배치도에서 원하는 구역과 대안 구역을 미리 정해 두세요.',
    link: 'https://weverse.io/nctwish/notice/40039?hl=ko',
    color: '#007451',
    source: '멜론티켓',
    advice: '2016년 XIA 공연은 5분 전 버튼이 나타나고 정각에 새로고침 없이 열렸습니다. 공연마다 다르니 이번 공지에서 자동 전환 여부를 확인하세요.',
    evidence: 'https://ticket.melon.com/customerservice/noticeInform.htm?noticeHeaderCode=&noticeNo=5',
    evidenceName: '새로고침 공지 사례',
    review: 'https://gelabts.tistory.com/entry/melon-ticketing',
  },
  {
    id: 'yes24' as const, site: 'day25', artist: 'SUPER JUNIOR-D&E', title: 'D&ESTIVAL',
    venue: '네이버 아레나 앳 인스파이어', dates: ['2027.01.09 (토) 18:00', '2027.01.10 (일) 16:00'],
    vip: 198000, standard: 168000, grade: '일반', total: 2,
    prepare: 'ANNIE 멤버십 가입 마감은 11월 19일이었어요. 11월 25일부터 30일까지 별도 인증이 필요했어요.',
    entry: '휠체어석은 전화 예매와 현장 수령만 가능해요. 증빙 서류를 확인하세요.',
    tip: '로그인한 계정과 팬클럽 가입 정보를 대조하세요.',
    color: '#a63d0a', source: 'YES24 티켓', link: 'https://m.ticket.yes24.com/Notice/18845',
    advice: '이 연습에서는 입장 후 보안문자를 입력하고 구역을 골라요.',
    evidence: 'https://m.ticket.yes24.com/Notice/18845', evidenceName: '공연 안내',
    review: 'https://m.ticket.yes24.com/Notice/18845',
  },
  {
    id: 'link' as const, site: '티켓웨이', artist: 'CNBLUE', title: 'KEEP DREAMIN’, KEEP RUNNIN’',
    venue: 'KSPO DOME', dates: ['2027.02.20 (토) 18:00', '2027.02.21 (일) 17:00'],
    vip: 165000, standard: 143000, grade: 'S', total: 4,
    prepare: 'CNBLUE 멤버십 인증 기간은 11월 16일부터 22일까지였어요. 선예매는 회차당 2매까지 가능했어요.',
    entry: '무통장입금은 예매 당일 23시 59분까지 입금해야 했어요. 이 연습에서는 한 자리만 선택해요.',
    tip: '선예매가 끝나면 잔여석과 취소석만 일반 예매로 열려요.',
    color: '#b21f47', source: '티켓링크', link: 'https://facility.ticketlink.co.kr/help/notice/66365',
    advice: '이 연습에서는 구역을 고른 뒤 보안문자를 입력해요. 좌석이 사라지면 다른 구역도 확인하세요.',
    evidence: 'https://facility.ticketlink.co.kr/help/notice/66365', evidenceName: '공연 안내',
    review: 'https://thedamza.com/ticketlink-concert-ticketing-tips/',
  },
];
export type Concert = typeof concerts[number];

export function ticketGrade(concert: Concert, { tier }: Pick<Section, 'tier'>) {
  if (concert.id === 'link') {
    return [
      { grade: 'R', price: concert.vip },
      { grade: 'S', price: concert.standard },
      { grade: 'A', price: 121000 },
    ][tier];
  }
  return tier === 0 ? { grade: 'VIP', price: concert.vip } : { grade: concert.grade, price: concert.standard };
}

export function ticketPrices(concert: Concert) {
  return (concert.id === 'link' ? [0, 1, 2] : [0, 1]).map((tier) => ticketGrade(concert, { tier }));
}
