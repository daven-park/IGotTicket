import { useState } from 'react';
import { DATE_OPTIONS } from './usePracticeGame';
import type { PracticeSeat } from './usePracticeContent';
import type { RoundSection } from './roundSections';

const practiceDateFormat = new Intl.DateTimeFormat('ko-KR', {
  timeZone: 'Asia/Seoul', month: 'long', day: 'numeric', weekday: 'short',
});
const practiceTimeFormat = new Intl.DateTimeFormat('ko-KR', {
  timeZone: 'Asia/Seoul', hour: '2-digit', minute: '2-digit', hourCycle: 'h23',
});
const DAY_MS = 24 * 60 * 60 * 1000;

export function DateSelection({ target, confirmLabel, onSubmit }: {
  target: number; confirmLabel: string; onSubmit: (date: number | null) => void;
}) {
  const [selectedDate, setSelectedDate] = useState<number | null>(null);
  const [scheduleStart] = useState(Date.now);
  // An example schedule for the game; the round number remains the answer.
  const schedule = (date: number) => scheduleStart + (date - 1) * DAY_MS;
  const dateLabel = (date: number) => practiceDateFormat.format(schedule(date));
  const showTime = (date: number) => practiceTimeFormat.format(schedule(date));
  return (
    <section className="practice-panel">
      <h2>회차 선택</h2>
      <p className="practice-date-guide">안내된 회차 <strong>
        {dateLabel(target)} <span data-testid="practice-date-target">{target}회차</span> {showTime(target)}
      </strong></p>
      <div className="practice-choices practice-step-choices practice-date-options">
        {DATE_OPTIONS.map((date) => (
          <button key={date} aria-label={`${date}회차`} aria-describedby={`practice-date-${date}`} aria-pressed={date === selectedDate} onClick={() => setSelectedDate(date)}>
            <span id={`practice-date-${date}`}>{dateLabel(date)} {showTime(date)}</span> <b>{date}회차</b>
          </button>
        ))}
      </div>
      <button className="practice-primary" onClick={() => onSubmit(selectedDate)}>{confirmLabel}</button>
    </section>
  );
}

export function SectionSelection({ sections, seats, confirmLabel, onSubmit }: {
  sections: RoundSection[]; seats?: PracticeSeat[] | null; confirmLabel: string; onSubmit: (section: string | null) => void;
}) {
  const [selectedSection, setSelectedSection] = useState<string | null>(null);
  const gradesBySection = new Map<string, Set<PracticeSeat['grade']>>();
  for (const seat of seats ?? []) {
    const grades = gradesBySection.get(seat.section) ?? new Set();
    grades.add(seat.grade);
    gradesBySection.set(seat.section, grades);
  }
  return (
    <section className="practice-panel">
      <h2>구역 선택</h2>
      <p className="practice-note">잔여석이 있는 구역을 고르세요. 0석 구역은 선택할 수 없습니다.</p>
      <div className="practice-choices practice-step-choices">
        {sections.map((section, index) => {
          const grades = gradesBySection.get(section.id);
          const gradeId = grades ? `practice-section-grade-${index}` : undefined;
          return (
            <div className="practice-section-option" key={section.id}>
              {grades && <span id={gradeId}>{Array.from(grades, (grade) => `${grade}석`).join(', ')}</span>}
              <button disabled={section.openCount === 0} aria-pressed={section.id === selectedSection} aria-describedby={gradeId}
                onClick={() => setSelectedSection(section.id)}>{section.label} 잔여 {section.openCount}석</button>
            </div>
          );
        })}
      </div>
      <button className="practice-primary" onClick={() => onSubmit(selectedSection)}>{confirmLabel}</button>
    </section>
  );
}
