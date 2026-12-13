import { useEffect, useState } from 'react';
import { Link, useParams } from 'react-router-dom';
import { getRealResult, getRealRoom } from '../api/real';
import type { RealRoom } from '../types/real';
import { QueueWaitScreen } from './QueueWait';

export default function RealQueue() {
  const { roomId } = useParams();
  return <QueuePopup key={roomId} roomId={Number(roomId)} />;
}

function QueuePopup({ roomId }: { roomId: number }) {
  const [room, setRoom] = useState<RealRoom>();
  const [clickMs, setClickMs] = useState<number | null>(null);
  const [failed, setFailed] = useState(false);

  useEffect(() => {
    if (!Number.isSafeInteger(roomId) || roomId <= 0) return;
    let active = true;
    getRealRoom(roomId).then((value) => { if (active) setRoom(value); })
      .catch(() => { if (active) setFailed(true); });
    getRealResult(roomId).then((value) => { if (active) setClickMs(value.clickMs); }).catch(() => {});
    return () => { active = false; };
  }, [roomId]);

  if (failed || !Number.isSafeInteger(roomId) || roomId <= 0) {
    return <main className="p-6"><p role="alert">공연 정보를 불러오지 못했습니다.</p><Link to="/real" className="underline">로비로</Link></main>;
  }
  if (!room) return <main className="p-6"><p role="status">공연 정보를 불러오는 중입니다.</p></main>;
  if (room.concertId === null) {
    return (
      <main className="space-y-2 p-6">
        <p>종료된 방의 대기열이 정리되었습니다.</p>
        <Link to={`/real/${roomId}/result`} className="underline">결과 보기</Link>
      </main>
    );
  }
  return <QueueWaitScreen concertId={room.concertId} real={{ room, clickMs }} />;
}
