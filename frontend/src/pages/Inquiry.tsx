import { useState, useEffect, FormEvent } from 'react';
import { Inquiry } from '../types/inquiry';
import { getMyInquiries, createInquiry } from '../api/inquiry';

// Dummy data — TODO: Phase 1 이후 실제 API 연동
const DUMMY_INQUIRIES: Inquiry[] = [
  {
    id: 1,
    title: '예매 취소 후 환불은 얼마나 걸리나요?',
    content: '콘서트 예매를 취소했는데 환불이 언제 처리되는지 문의드립니다.',
    status: 'ANSWERED',
    createdAt: '2026-05-15T10:00:00',
    answer: '환불은 영업일 기준 3~5일 내로 처리됩니다. 불편을 드려서 죄송합니다.',
  },
  {
    id: 2,
    title: '좌석 변경이 가능한가요?',
    content: '예매한 좌석을 다른 구역으로 변경하고 싶습니다.',
    status: 'PENDING',
    createdAt: '2026-05-18T14:30:00',
  },
];

function formatDate(dateStr: string) {
  return new Date(dateStr).toLocaleDateString('ko-KR', {
    year: 'numeric', month: 'long', day: 'numeric',
  });
}

export default function InquiryPage() {
  const [inquiries, setInquiries] = useState<Inquiry[]>([]);
  const [loading, setLoading] = useState(true);
  const [showForm, setShowForm] = useState(false);
  const [title, setTitle] = useState('');
  const [content, setContent] = useState('');
  const [submitting, setSubmitting] = useState(false);
  const [expandedId, setExpandedId] = useState<number | null>(null);

  useEffect(() => {
    (async () => {
      try {
        // TODO: Phase 1 이후 실제 API 연동
        const data = await getMyInquiries();
        setInquiries(data);
      } catch {
        setInquiries(DUMMY_INQUIRIES);
      } finally {
        setLoading(false);
      }
    })();
  }, []);

  const handleSubmit = async (e: FormEvent) => {
    e.preventDefault();
    if (!title.trim() || !content.trim()) return;
    setSubmitting(true);
    try {
      // TODO: Phase 1 이후 실제 API 연동
      const newInquiry = await createInquiry({ title: title.trim(), content: content.trim() });
      setInquiries((prev) => [newInquiry, ...prev]);
    } catch {
      // Dummy: add locally
      const dummy: Inquiry = {
        id: Date.now(),
        title: title.trim(),
        content: content.trim(),
        status: 'PENDING',
        createdAt: new Date().toISOString(),
      };
      setInquiries((prev) => [dummy, ...prev]);
    } finally {
      setTitle('');
      setContent('');
      setShowForm(false);
      setSubmitting(false);
    }
  };

  return (
    <div className="mx-auto max-w-3xl px-4 sm:px-6 py-12">
      <div className="mb-8 flex items-center justify-between">
        <div>
          <h1 className="font-display text-4xl font-bold text-zinc-900 dark:text-white mb-2">문의</h1>
          <p className="text-zinc-500 text-sm">궁금한 점을 문의하세요</p>
        </div>
        <button
          onClick={() => setShowForm(!showForm)}
          className="px-4 py-2 rounded-xl bg-indigo-600 text-white font-bold text-sm hover:bg-indigo-500 active:scale-95 transition-all shadow-sm"
        >
          {showForm ? '취소' : '문의 작성'}
        </button>
      </div>

      {/* Write form */}
      {showForm && (
        <div className="bg-white dark:bg-zinc-900 border border-zinc-100 dark:border-zinc-800 rounded-2xl p-6 mb-6 shadow-sm">
          <h2 className="text-sm font-bold text-zinc-700 dark:text-zinc-300 mb-4">새 문의 작성</h2>
          <form onSubmit={handleSubmit} className="space-y-4">
            <div>
              <label className="block text-xs font-semibold text-zinc-500 dark:text-zinc-400 uppercase tracking-widest mb-2">제목</label>
              <input
                type="text"
                value={title}
                onChange={(e) => setTitle(e.target.value)}
                placeholder="문의 제목을 입력하세요"
                required
                className="w-full bg-zinc-50 dark:bg-zinc-800 border border-zinc-200 dark:border-zinc-700 rounded-xl px-4 py-3 text-sm text-zinc-900 dark:text-white placeholder-zinc-400 dark:placeholder-zinc-600 focus:outline-none focus:border-indigo-500 focus:ring-2 focus:ring-indigo-500/20 transition-all"
              />
            </div>
            <div>
              <label className="block text-xs font-semibold text-zinc-500 dark:text-zinc-400 uppercase tracking-widest mb-2">내용</label>
              <textarea
                value={content}
                onChange={(e) => setContent(e.target.value)}
                placeholder="문의 내용을 자세히 입력해주세요"
                required
                rows={5}
                className="w-full bg-zinc-50 dark:bg-zinc-800 border border-zinc-200 dark:border-zinc-700 rounded-xl px-4 py-3 text-sm text-zinc-900 dark:text-white placeholder-zinc-400 dark:placeholder-zinc-600 focus:outline-none focus:border-indigo-500 focus:ring-2 focus:ring-indigo-500/20 transition-all resize-none"
              />
            </div>
            <button
              type="submit"
              disabled={submitting}
              className="w-full py-3 rounded-xl bg-indigo-600 text-white font-bold text-sm hover:bg-indigo-500 disabled:opacity-50 transition-all shadow-sm"
            >
              {submitting ? '제출 중...' : '문의 제출'}
            </button>
          </form>
        </div>
      )}

      {/* Inquiry list */}
      {loading ? (
        <div className="space-y-4">
          {[1, 2].map((i) => (
            <div key={i} className="bg-white dark:bg-zinc-900 border border-zinc-100 dark:border-zinc-800 rounded-2xl p-6 animate-pulse shadow-sm">
              <div className="h-5 bg-zinc-100 dark:bg-zinc-800 rounded w-2/3 mb-3" />
              <div className="h-3 bg-zinc-100 dark:bg-zinc-800 rounded w-1/4" />
            </div>
          ))}
        </div>
      ) : inquiries.length === 0 ? (
        <div className="flex flex-col items-center justify-center py-32 text-center">
          <p className="text-xl text-zinc-400 font-medium mb-2">문의 내역이 없습니다</p>
          <p className="text-sm text-zinc-400 dark:text-zinc-600">궁금한 점이 있으면 문의를 남겨주세요</p>
        </div>
      ) : (
        <div className="space-y-3">
          {inquiries.map((inquiry) => (
            <div
              key={inquiry.id}
              className="bg-white dark:bg-zinc-900 border border-zinc-100 dark:border-zinc-800 rounded-2xl overflow-hidden shadow-sm"
            >
              <button
                onClick={() => setExpandedId(expandedId === inquiry.id ? null : inquiry.id)}
                className="w-full p-5 text-left flex items-center justify-between gap-4 hover:bg-zinc-50 dark:hover:bg-zinc-800/50 transition-colors"
              >
                <div className="flex items-center gap-3 min-w-0">
                  {inquiry.status === 'ANSWERED' ? (
                    <span className="flex-shrink-0 px-2.5 py-1 rounded-full bg-emerald-100 dark:bg-green-500/20 text-emerald-700 dark:text-green-400 text-xs font-bold">
                      답변완료
                    </span>
                  ) : (
                    <span className="flex-shrink-0 px-2.5 py-1 rounded-full bg-amber-100 dark:bg-yellow-500/20 text-amber-700 dark:text-yellow-400 text-xs font-bold">
                      처리중
                    </span>
                  )}
                  <span className="text-sm font-medium text-zinc-900 dark:text-white truncate">{inquiry.title}</span>
                </div>
                <div className="flex items-center gap-3 flex-shrink-0">
                  <span className="text-xs text-zinc-400 dark:text-zinc-600">{formatDate(inquiry.createdAt)}</span>
                  <svg
                    className={`w-4 h-4 text-zinc-400 dark:text-zinc-500 transition-transform ${expandedId === inquiry.id ? 'rotate-180' : ''}`}
                    fill="none" stroke="currentColor" viewBox="0 0 24 24"
                  >
                    <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M19 9l-7 7-7-7" />
                  </svg>
                </div>
              </button>

              {expandedId === inquiry.id && (
                <div className="border-t border-zinc-100 dark:border-zinc-800 p-5 space-y-4">
                  <div className="bg-zinc-50 dark:bg-zinc-800/50 rounded-xl p-4">
                    <p className="text-xs text-zinc-500 mb-2 font-semibold">문의 내용</p>
                    <p className="text-sm text-zinc-700 dark:text-zinc-300 whitespace-pre-line">{inquiry.content}</p>
                  </div>
                  {inquiry.answer && (
                    <div className="bg-emerald-50 dark:bg-green-500/5 border border-emerald-200 dark:border-green-500/20 rounded-xl p-4">
                      <p className="text-xs text-emerald-600 dark:text-green-500 mb-2 font-semibold">답변</p>
                      <p className="text-sm text-zinc-700 dark:text-zinc-300 whitespace-pre-line">{inquiry.answer}</p>
                    </div>
                  )}
                </div>
              )}
            </div>
          ))}
        </div>
      )}
    </div>
  );
}
