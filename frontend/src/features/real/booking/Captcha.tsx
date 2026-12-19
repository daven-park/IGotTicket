import { useId, useRef, useState, type FormEvent, type KeyboardEvent } from 'react';
import { generateCaptcha, verifyCaptcha } from '../../practice/engine';

export function Captcha({ onVerified, onBack }: { onVerified: () => void; onBack: () => void }) {
  const titleId = useId();
  const inputId = useId();
  const descriptionId = useId();
  const inputRef = useRef<HTMLInputElement>(null);
  const submitRef = useRef<HTMLButtonElement>(null);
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
      inputRef.current?.focus();
    }
  }

  function onKeyDown(event: KeyboardEvent<HTMLElement>) {
    if (event.key === 'Escape') {
      event.preventDefault();
      onBack();
    }
    if (event.key === 'Tab') {
      const first = inputRef.current;
      const last = submitRef.current;
      const boundary = event.shiftKey ? first : last;
      if (event.target === boundary) {
        event.preventDefault();
        (event.shiftKey ? last : first)?.focus();
      }
    }
  }

  return (
    <div className="fixed inset-0 z-20 flex overflow-y-auto overscroll-contain bg-black/60 p-4">
      <section role="dialog" aria-modal="true" aria-labelledby={titleId} aria-describedby={descriptionId}
        onKeyDown={onKeyDown} className="m-auto w-full max-w-[400px] rounded-[var(--ticket-radius)] border-t-4 border-[var(--ticket)] bg-white p-5 text-[#0a0a0a] shadow-2xl sm:p-7">
        <h2 id={titleId} className="text-lg font-extrabold">보안문자 입력</h2>
        <p id={descriptionId} className="mt-3 text-sm text-[#555]">아래 문자를 입력하세요. 대소문자는 구분하지 않습니다.</p>
        <p aria-label="표시된 보안문자"
          className="my-4 flex min-h-[72px] items-center justify-center gap-2 bg-[repeating-linear-gradient(135deg,#f0f0f0_0_8px,#e4e4e4_8px_16px)] text-center font-mono text-3xl font-bold text-[#3a3a3c] sm:gap-3 sm:text-4xl">
          {Array.from(code, (letter, index) => (
            <span key={index} className="odd:-rotate-6 even:rotate-6 [&:nth-child(2)]:text-[#c20033] [&:nth-child(4)]:text-[#1265a6]">{letter}</span>
          ))}
        </p>
        <form onSubmit={submit} className="space-y-3">
          <label htmlFor={inputId} className="block text-sm font-bold">문자 입력</label>
          <input id={inputId} ref={inputRef} autoFocus autoComplete="off" spellCheck={false} maxLength={code.length}
            aria-invalid={invalid} value={input} onChange={(event) => setInput(event.target.value)}
            className="min-h-[48px] w-full border border-[#c7c7cc] px-3 font-mono text-lg uppercase tracking-widest" />
          {invalid && <p role="alert" className="text-sm text-[#c20033]">보안문자가 일치하지 않습니다. 새 문자를 입력해 주세요.</p>}
          <div className="grid grid-cols-[1fr_2fr] gap-2">
            <button type="button" onClick={onBack} className="min-h-[52px] border border-[#c7c7cc] px-4 text-sm font-bold">닫기</button>
            <button type="submit" ref={submitRef} className="ticket-primary">입력 완료</button>
          </div>
        </form>
      </section>
    </div>
  );
}
