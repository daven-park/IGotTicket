import { useId, useState, type FormEvent } from 'react';
import { generateCaptcha, verifyCaptcha } from '../../practice/engine';

export function Captcha({ onVerified, onBack }: { onVerified: () => void; onBack: () => void }) {
  const titleId = useId();
  const inputId = useId();
  const [code, setCode] = useState(() => generateCaptcha(Math.random));
  const [input, setInput] = useState('');
  const [invalid, setInvalid] = useState(false);

  function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (verifyCaptcha(code, input)) onVerified();
    else {
      setInvalid(true);
      setInput('');
      setCode(generateCaptcha(Math.random));
    }
  }

  return (
    <div className="fixed inset-0 z-20 flex overflow-y-auto bg-slate-950/65 p-4">
      <section
        role="dialog" aria-modal="true" aria-labelledby={titleId}
        onKeyDown={(event) => { if (event.key === 'Escape') onBack(); }}
        className="m-auto w-full max-w-sm rounded-lg bg-white p-5 text-slate-900 shadow-2xl"
      >
        <h2 id={titleId} className="text-lg font-bold">보안문자</h2>
        <p aria-label="표시된 보안문자" className="my-4 rounded bg-slate-100 p-3 text-center font-mono text-2xl font-bold tracking-[0.22em] text-indigo-900">{code}</p>
        <form onSubmit={submit} className="space-y-3">
          <label htmlFor={inputId} className="block text-sm font-semibold">보안문자 입력</label>
          <input id={inputId} autoFocus autoComplete="off" spellCheck={false} maxLength={code.length}
            aria-invalid={invalid} value={input} onChange={(event) => setInput(event.target.value)}
            className="w-full rounded border border-slate-400 p-2 font-mono uppercase" />
          {invalid && <p role="alert" className="text-sm text-rose-700">보안문자가 일치하지 않습니다. 새 문자를 입력해 주세요.</p>}
          <div className="flex justify-end gap-2">
            <button type="button" onClick={onBack} className="rounded border border-slate-300 px-4 py-2 text-sm">닫기</button>
            <button type="submit" className="rounded bg-indigo-700 px-4 py-2 text-sm font-semibold text-white">입력 완료</button>
          </div>
        </form>
      </section>
    </div>
  );
}
