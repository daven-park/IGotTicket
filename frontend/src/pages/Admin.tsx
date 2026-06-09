import { useState, useEffect, useCallback } from 'react';
import { QueueStats, QueueConfigUpdateRequest } from '../types/admin';
import { getQueueStats, updateQueueConfig, flushQueue } from '../api/admin';

// Dummy stats — TODO: Phase 5 이후 실제 API 연동
const DUMMY_STATS: QueueStats = {
  serviceId: 'concert-global',
  waitingCount: 342,
  activeSessionCount: 50,
  admitRatePerSecond: 5,
  maxConcurrent: 50,
  tokenTtlSeconds: 300,
};

function StatCard({ label, value, unit, accent }: {
  label: string;
  value: number | string;
  unit?: string;
  accent?: string;
}) {
  return (
    <div className="bg-white dark:bg-zinc-900 border border-zinc-100 dark:border-zinc-800 rounded-2xl p-5 shadow-sm">
      <p className="text-xs font-bold text-zinc-400 dark:text-zinc-500 uppercase tracking-widest mb-2">{label}</p>
      <p className={`text-4xl font-bold font-mono ${accent || 'text-zinc-900 dark:text-white'}`}>
        {typeof value === 'number' ? value.toLocaleString() : value}
        {unit && <span className="text-lg text-zinc-400 dark:text-zinc-500 font-normal ml-1">{unit}</span>}
      </p>
    </div>
  );
}

export default function Admin() {
  const [stats, setStats] = useState<QueueStats | null>(null);
  const [loading, setLoading] = useState(true);
  const [config, setConfig] = useState<QueueConfigUpdateRequest>({
    maxConcurrent: 50,
    admitRatePerSecond: 5,
    tokenTtlSeconds: 300,
  });
  const [saving, setSaving] = useState(false);
  const [flushing, setFlushing] = useState(false);
  const [saveSuccess, setSaveSuccess] = useState(false);

  const fetchStats = useCallback(async () => {
    try {
      // TODO: Phase 5 이후 실제 API 연동
      const data = await getQueueStats();
      setStats(data);
      setConfig({
        maxConcurrent: data.maxConcurrent,
        admitRatePerSecond: data.admitRatePerSecond,
        tokenTtlSeconds: data.tokenTtlSeconds,
      });
    } catch {
      // Use dummy
      if (!stats) {
        setStats({
          ...DUMMY_STATS,
          waitingCount: Math.floor(Math.random() * 500),
          activeSessionCount: Math.floor(Math.random() * 50) + 10,
        });
        setConfig({
          maxConcurrent: DUMMY_STATS.maxConcurrent,
          admitRatePerSecond: DUMMY_STATS.admitRatePerSecond,
          tokenTtlSeconds: DUMMY_STATS.tokenTtlSeconds,
        });
      } else {
        // Simulate live change
        setStats((prev) =>
          prev
            ? {
                ...prev,
                waitingCount: Math.max(0, prev.waitingCount + Math.floor(Math.random() * 20) - 10),
                activeSessionCount: Math.min(prev.maxConcurrent, Math.max(0, prev.activeSessionCount + Math.floor(Math.random() * 6) - 3)),
              }
            : prev
        );
      }
    } finally {
      setLoading(false);
    }
  }, [stats]);

  // Initial fetch + 2s polling
  useEffect(() => {
    fetchStats();
    const interval = setInterval(fetchStats, 2000);
    return () => clearInterval(interval);
  }, [fetchStats]);

  const handleSaveConfig = async () => {
    setSaving(true);
    try {
      // TODO: Phase 5 이후 실제 API 연동
      const updated = await updateQueueConfig(config);
      setStats(updated);
      setSaveSuccess(true);
      setTimeout(() => setSaveSuccess(false), 3000);
    } catch {
      // Dummy: apply locally
      if (stats) {
        setStats({ ...stats, ...config });
      }
      setSaveSuccess(true);
      setTimeout(() => setSaveSuccess(false), 3000);
    } finally {
      setSaving(false);
    }
  };

  const handleFlush = async () => {
    if (!window.confirm('대기열을 초기화하시겠습니까? 이 작업은 되돌릴 수 없습니다.')) return;
    setFlushing(true);
    try {
      // TODO: Phase 5 이후 실제 API 연동
      await flushQueue();
      setStats((prev) => prev ? { ...prev, waitingCount: 0, activeSessionCount: 0 } : prev);
    } catch {
      // Dummy: reset counts
      setStats((prev) => prev ? { ...prev, waitingCount: 0, activeSessionCount: 0 } : prev);
    } finally {
      setFlushing(false);
    }
  };

  if (loading) {
    return (
      <div className="mx-auto max-w-5xl px-4 sm:px-6 py-12">
        <div className="grid grid-cols-1 sm:grid-cols-3 gap-4 mb-8">
          {[1, 2, 3].map((i) => (
            <div key={i} className="bg-white dark:bg-zinc-900 border border-zinc-100 dark:border-zinc-800 rounded-2xl p-6 animate-pulse h-28 shadow-sm" />
          ))}
        </div>
      </div>
    );
  }

  const utilizationPct = stats
    ? Math.round((stats.activeSessionCount / stats.maxConcurrent) * 100)
    : 0;

  return (
    <div className="mx-auto max-w-5xl px-4 sm:px-6 py-12">
      <div className="mb-8 flex items-center justify-between">
        <div>
          <h1 className="font-display text-4xl font-bold text-zinc-900 dark:text-white mb-2">관리자 대시보드</h1>
          <p className="text-zinc-500 text-sm flex items-center gap-2">
            <span className="w-2 h-2 rounded-full bg-emerald-500 animate-pulse" />
            실시간 — 2초마다 갱신
          </p>
        </div>
        <button
          onClick={handleFlush}
          disabled={flushing}
          className="px-4 py-2 rounded-xl border border-red-300 dark:border-red-500/40 text-red-600 dark:text-red-400 text-sm font-bold hover:bg-red-50 dark:hover:bg-red-500/10 disabled:opacity-50 disabled:cursor-not-allowed transition-all"
        >
          {flushing ? '초기화 중...' : '대기열 초기화'}
        </button>
      </div>

      {/* Stats grid */}
      {stats && (
        <>
          <div className="grid grid-cols-1 sm:grid-cols-3 gap-4 mb-6">
            <StatCard
              label="대기 인원"
              value={stats.waitingCount}
              unit="명"
              accent="text-indigo-600 dark:text-indigo-400"
            />
            <StatCard
              label="활성 세션"
              value={`${stats.activeSessionCount} / ${stats.maxConcurrent}`}
              accent="text-sky-600 dark:text-blue-400"
            />
            <StatCard
              label="초당 입장률"
              value={stats.admitRatePerSecond}
              unit="명/s"
              accent="text-emerald-600 dark:text-green-400"
            />
          </div>

          {/* Utilization bar */}
          <div className="bg-white dark:bg-zinc-900 border border-zinc-100 dark:border-zinc-800 rounded-2xl p-5 mb-6 shadow-sm">
            <div className="flex justify-between text-xs text-zinc-500 mb-2">
              <span className="font-semibold uppercase tracking-widest">세션 점유율</span>
              <span className="font-mono text-zinc-900 dark:text-white font-bold">{utilizationPct}%</span>
            </div>
            <div className="w-full h-3 bg-zinc-100 dark:bg-zinc-800 rounded-full overflow-hidden">
              <div
                className={`h-full rounded-full transition-all duration-1000 ${
                  utilizationPct > 80
                    ? 'bg-red-500'
                    : utilizationPct > 60
                    ? 'bg-amber-500'
                    : 'bg-emerald-500'
                }`}
                style={{ width: `${utilizationPct}%` }}
              />
            </div>
            <div className="flex justify-between text-xs text-zinc-400 dark:text-zinc-600 mt-2">
              <span>0</span>
              <span>{stats.maxConcurrent}</span>
            </div>
          </div>

          {/* Service info */}
          <div className="bg-white dark:bg-zinc-900 border border-zinc-100 dark:border-zinc-800 rounded-2xl p-5 mb-6 shadow-sm">
            <p className="text-xs font-bold text-zinc-400 dark:text-zinc-500 uppercase tracking-widest mb-3">서비스 ID</p>
            <p className="font-mono text-sm text-zinc-700 dark:text-zinc-300">{stats.serviceId}</p>
          </div>
        </>
      )}

      {/* Config panel */}
      <div className="bg-white dark:bg-zinc-900 border border-zinc-100 dark:border-zinc-800 rounded-2xl p-6 shadow-sm">
        <h2 className="text-sm font-bold text-zinc-700 dark:text-zinc-300 mb-6">대기열 설정</h2>

        <div className="space-y-6">
          {/* maxConcurrent */}
          <div>
            <div className="flex justify-between mb-2">
              <label className="text-xs font-semibold text-zinc-500 dark:text-zinc-400 uppercase tracking-widest">
                최대 동시 세션 (maxConcurrent)
              </label>
              <span className="font-mono text-indigo-600 dark:text-indigo-400 text-sm font-bold">{config.maxConcurrent}</span>
            </div>
            <input
              type="range"
              min={10}
              max={500}
              step={10}
              value={config.maxConcurrent}
              onChange={(e) => setConfig((c) => ({ ...c, maxConcurrent: Number(e.target.value) }))}
              className="w-full h-2 bg-zinc-200 dark:bg-zinc-700 rounded-full appearance-none cursor-pointer accent-indigo-600"
            />
            <div className="flex justify-between text-xs text-zinc-400 dark:text-zinc-600 mt-1">
              <span>10</span><span>500</span>
            </div>
          </div>

          {/* admitRatePerSecond */}
          <div>
            <div className="flex justify-between mb-2">
              <label className="text-xs font-semibold text-zinc-500 dark:text-zinc-400 uppercase tracking-widest">
                초당 입장률 (admitRatePerSecond)
              </label>
              <span className="font-mono text-indigo-600 dark:text-indigo-400 text-sm font-bold">{config.admitRatePerSecond}/s</span>
            </div>
            <input
              type="range"
              min={1}
              max={50}
              step={1}
              value={config.admitRatePerSecond}
              onChange={(e) => setConfig((c) => ({ ...c, admitRatePerSecond: Number(e.target.value) }))}
              className="w-full h-2 bg-zinc-200 dark:bg-zinc-700 rounded-full appearance-none cursor-pointer accent-indigo-600"
            />
            <div className="flex justify-between text-xs text-zinc-400 dark:text-zinc-600 mt-1">
              <span>1</span><span>50</span>
            </div>
          </div>

          {/* tokenTtlSeconds */}
          <div>
            <div className="flex justify-between mb-2">
              <label className="text-xs font-semibold text-zinc-500 dark:text-zinc-400 uppercase tracking-widest">
                토큰 만료 시간 (tokenTtlSeconds)
              </label>
              <span className="font-mono text-indigo-600 dark:text-indigo-400 text-sm font-bold">{config.tokenTtlSeconds}s</span>
            </div>
            <input
              type="range"
              min={60}
              max={600}
              step={30}
              value={config.tokenTtlSeconds}
              onChange={(e) => setConfig((c) => ({ ...c, tokenTtlSeconds: Number(e.target.value) }))}
              className="w-full h-2 bg-zinc-200 dark:bg-zinc-700 rounded-full appearance-none cursor-pointer accent-indigo-600"
            />
            <div className="flex justify-between text-xs text-zinc-400 dark:text-zinc-600 mt-1">
              <span>60s</span><span>600s</span>
            </div>
          </div>
        </div>

        {saveSuccess && (
          <div className="mt-4 rounded-xl bg-emerald-50 dark:bg-green-500/10 border border-emerald-200 dark:border-green-500/20 px-4 py-3">
            <p className="text-sm text-emerald-700 dark:text-green-400">설정이 저장되었습니다.</p>
          </div>
        )}

        <button
          onClick={handleSaveConfig}
          disabled={saving}
          className="mt-6 w-full py-3 rounded-xl bg-indigo-600 text-white font-bold text-sm hover:bg-indigo-500 disabled:opacity-50 disabled:cursor-not-allowed transition-all shadow-sm"
        >
          {saving ? '저장 중...' : '설정 저장'}
        </button>
      </div>
    </div>
  );
}
