import { useState } from 'react';
import { DATE_OPTIONS } from './usePracticeGame';
import type { RoundSection } from './roundSections';

export function DateSelection({ target, confirmLabel, onSubmit }: {
  target: number; confirmLabel: string; onSubmit: (date: number | null) => void;
}) {
  const [selectedDate, setSelectedDate] = useState<number | null>(null);
  return (
    <section className="practice-panel">
      <h2>회차 선택</h2>
      <p>안내 회차: <strong data-testid="practice-date-target">{target}회차</strong></p>
      <div className="practice-choices practice-step-choices">
        {DATE_OPTIONS.map((date) => (
          <button key={date} aria-pressed={date === selectedDate} onClick={() => setSelectedDate(date)}>{date}회차</button>
        ))}
      </div>
      <button className="practice-primary" onClick={() => onSubmit(selectedDate)}>{confirmLabel}</button>
    </section>
  );
}

export function SectionSelection({ sections, confirmLabel, onSubmit }: {
  sections: RoundSection[]; confirmLabel: string; onSubmit: (section: string | null) => void;
}) {
  const [selectedSection, setSelectedSection] = useState<string | null>(null);
  return (
    <section className="practice-panel">
      <h2>구역 선택</h2>
      <div className="practice-choices practice-step-choices">
        {sections.map((section) => (
          <button key={section.id} disabled={section.openCount === 0} aria-pressed={section.id === selectedSection}
            onClick={() => setSelectedSection(section.id)}>{section.label} 잔여 {section.openCount}석</button>
        ))}
      </div>
      <button className="practice-primary" onClick={() => onSubmit(selectedSection)}>{confirmLabel}</button>
    </section>
  );
}
