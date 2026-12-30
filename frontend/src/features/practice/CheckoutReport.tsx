export type Times = { verification: number; seats: number; payment: number };

export function CheckoutReport({ ms, times, losses }: { ms: number; times: Times; losses: number }) {
  const rows = [
    ['보안문자', times.verification, '입력 전에 영문과 한글 전환 상태를 확인하세요.'],
    ['좌석 선택', times.seats, '원하는 구역과 대안 구역을 미리 정해 보세요.'],
    ['결제', times.payment, '수령 방법과 결제 수단을 미리 정해 보세요.'],
  ] as const;
  const slowest = rows.reduce((a, b) => b[1] > a[1] ? b : a);
  return (
    <section aria-label="단계별 기록" className="border border-slate-200 bg-white p-4 text-left text-sm text-slate-900">
      <h3 className="font-extrabold">단계별 소요 시간</h3>
      <dl className="my-3 grid grid-cols-2 gap-3 tabular-nums">
        <div><dt>정각 클릭</dt><dd>{(ms / 1000).toFixed(3)}초</dd></div>
        {rows.map(([label, duration]) => <div key={label}><dt>{label}</dt><dd>{(duration / 1000).toFixed(2)}초</dd></div>)}
      </dl>
      <p>{losses ? '선점 실패 ' + losses + '회. 대안 구역을 미리 정해 두세요.' : slowest[2]}</p>
      <p className="mt-2 text-xs text-slate-600">대기 제외, 재시도와 입장 후 기록을 본 시간 포함</p>
    </section>
  );
}
