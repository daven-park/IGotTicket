import { useRef, useState, type FormEvent } from 'react';
import { Link } from 'react-router-dom';
import { generateCaptcha, verifyCaptcha } from '../features/practice/engine';

const count = 5;
const levels = {
  쉬움: { hint: '반듯한 글자', style: '' },
  보통: { hint: '실전처럼 기울어진 글자', style: 'odd:-rotate-6 even:rotate-6' },
  어려움: { hint: '높이와 기울기가 다른 글자', style: 'odd:-rotate-15 even:rotate-15 odd:translate-y-1 even:-translate-y-1' },
};
type Level = keyof typeof levels;
type Result = { ms: number; errors: number };
type Round = { code: string; since: number; errors: number };
const primary = 'min-h-12 w-full rounded-lg bg-[#d60039] font-bold text-white hover:bg-[#b50031] disabled:bg-slate-200 disabled:text-slate-500';
const seconds = (ms: number) => (ms / 1000).toFixed(2) + '초';

function Letters({ level, code }: { level: Level; code: string }) {
  const background = level === '쉬움' ? 'bg-slate-100'
    : 'bg-[repeating-linear-gradient(135deg,#f5f6fa_0_8px,#e7eaf1_8px_16px)]';
  return (
    <div role="img" aria-label="표시된 보안문자"
      className={`${background} flex h-20 items-center justify-center gap-3 rounded-lg font-mono text-3xl font-bold sm:text-4xl`}>
      {Array.from(code, (letter, i) => (
        <span key={i} className={`${levels[level].style} [&:nth-child(2)]:text-[#bd0032] [&:nth-child(4)]:text-[#1265a6]`}>{letter}</span>
      ))}
    </div>
  );
}

function Analysis({ results, retry, reset }: { results: Result[]; retry: () => void; reset: () => void }) {
  const total = results.reduce((sum, item) => sum + item.ms, 0);
  const attempts = results.reduce((sum, item) => sum + item.errors, count);
  return (
    <>
      <h1 className="text-2xl font-extrabold">연습 결과</h1>
      <dl className="grid grid-cols-2 gap-3 rounded-xl bg-slate-100 p-4 text-sm text-slate-600">
        <div className="col-span-2 border-b border-slate-300 pb-3">
          <dt>정확도 (정답 {count} / 제출 {attempts})</dt>
          <dd className="text-3xl font-black text-[#c20033]">{(100 * count / attempts).toFixed(1)}%</dd>
        </div>
        <div><dt>총 시간</dt><dd className="text-xl font-bold text-slate-950">{seconds(total)}</dd></div>
        <div><dt>문제당 평균</dt><dd className="text-xl font-bold text-slate-950">{seconds(total / count)}</dd></div>
      </dl>
      <ol className="divide-y divide-slate-200 text-sm tabular-nums">
        {results.map(({ ms, errors }, i) => (
          <li key={i} className="flex justify-between py-2">
            <span>{i + 1}번</span>
            <span className={errors ? 'text-[#bc0030]' : 'text-slate-500'}>{errors ? `오답 ${errors}회` : '한 번에 성공'}</span>
            <strong>{seconds(ms)}</strong>
          </li>
        ))}
      </ol>
      <button autoFocus className={primary} onClick={retry}>재도전</button>
      <button className="min-h-11 font-bold" onClick={reset}>난이도 변경</button>
    </>
  );
}

export default function CaptchaPractice() {
  const [level, setLevel] = useState<Level>('보통');
  const [round, setRound] = useState<Round | null>(null);
  const [results, setResults] = useState<Result[]>([]);
  const [value, setValue] = useState('');
  const input = useRef<HTMLInputElement>(null);
  const ready = /^[a-zA-Z]{6}$/.test(value);

  function start() {
    setResults([]);
    setValue('');
    setRound({ code: generateCaptcha(Math.random), since: performance.now(), errors: 0 });
  }

  function submit(event: FormEvent) {
    event.preventDefault();
    if (!round || !ready) return;
    const now = performance.now();
    setValue('');
    input.current?.focus();
    if (!verifyCaptcha(round.code, value)) {
      let code = generateCaptcha(Math.random);
      // 같은 문자열이 다시 뽑혀도 반복 추첨 없이 다른 문제를 보장한다.
      if (code === round.code) {
        const nextLetter = String.fromCharCode(65 + (code.charCodeAt(0) - 65 + 1) % 26);
        code = nextLetter + code.slice(1);
      }
      setRound({ ...round, code, errors: round.errors + 1 });
      return;
    }
    const next = [...results, { ms: now - round.since, errors: round.errors }];
    setResults(next);
    setRound(next.length === count ? null : { code: generateCaptcha(Math.random), since: now, errors: 0 });
  }

  return (
    <main className="flex min-h-dvh bg-[#10101c] p-3 text-slate-950 sm:p-6">
      <section className={`${round ? 'mt-2 sm:my-auto' : 'my-auto'} mx-auto grid h-fit w-full max-w-[420px] gap-4 rounded-2xl bg-white p-5 shadow-xl sm:p-7`}>
        {round ? (
          <form className="grid gap-3" onSubmit={submit} onKeyDown={event => {
            if (event.nativeEvent.isComposing) {
              if (event.key === 'Enter') event.preventDefault();
              return;
            }
            if (event.key === 'Escape') setRound(null);
          }}>
            <div className="flex items-center justify-between">
              <h1 className="text-xl font-extrabold">보안문자 입력</h1>
              <span className="text-sm text-slate-600">{level} <strong aria-live="polite">{results.length + 1} / {count}</strong></span>
            </div>
            <Letters code={round.code} level={level} />
            <input ref={input} autoFocus aria-label="보안문자 입력" aria-describedby="feedback"
              autoComplete="off" autoCapitalize="characters" autoCorrect="off" spellCheck={false}
              enterKeyHint="done" maxLength={6} value={value} onChange={event => setValue(event.target.value)}
              className="min-h-12 w-full rounded-lg border border-slate-400 text-center font-mono text-xl tracking-[.35em] uppercase focus:outline-2 focus:outline-[#d60039]" />
            <div id="feedback" className="min-h-5 text-sm text-slate-600">
              {round.errors && !value ? <p role="alert" className="text-[#bc0030]">일치하지 않습니다. 새 문자를 입력하세요.</p>
                : /[^a-zA-Z]/.test(value) ? '영문 키보드로 바꿔 주세요.' : '영문 6자, 대소문자 구분 없음'}
            </div>
            <div className="grid grid-cols-[1fr_2fr] gap-2">
              <button type="button" className="rounded-lg border border-slate-300" onClick={() => setRound(null)}>나가기</button>
              <button type="submit" className={primary} disabled={!ready}>입력 완료</button>
            </div>
          </form>
        ) : results.length === count ? (
          <Analysis results={results} retry={start} reset={() => setResults([])} />
        ) : (
          <>
            <h1 className="text-2xl font-extrabold">보안문자 연습</h1>
            <p className="text-sm leading-6 text-slate-600">영문 6자를 입력하고 Enter 또는 입력 완료를 누르세요. 대소문자는 구분하지 않아요. {count}문제를 풀면 시간과 정확도를 확인할 수 있어요.</p>
            <fieldset>
              <legend className="mb-2 text-sm font-bold">난이도</legend>
              <div className="grid grid-cols-3 gap-2">
                {(Object.keys(levels) as Level[]).map(option => (
                  <label key={option} className="relative grid min-h-11 cursor-pointer place-items-center rounded-lg border border-slate-300 font-bold has-checked:border-[#d60039] has-checked:bg-rose-50 has-checked:text-[#bc0030] focus-within:outline-2">
                    <input type="radio" name="level" className="absolute inset-0 h-full w-full cursor-pointer opacity-0"
                      checked={level === option} onChange={() => setLevel(option)} />
                    {option}
                  </label>
                ))}
              </div>
            </fieldset>
            <Letters code="TICKET" level={level} />
            <p className="text-center text-sm text-slate-600">{levels[level].hint}</p>
            <button className={primary} onClick={start}>연습 시작</button>
            <Link className="py-2 text-center text-sm text-slate-600 underline" to="/">연습 홈으로</Link>
          </>
        )}
      </section>
    </main>
  );
}
