import ConcertCarousel from '../components/ConcertCarousel';
import FeatureComingSoon from '../components/FeatureComingSoon';
import { features } from '../config/features';
import ExternalConcerts from './ExternalConcerts';

export default function Concerts() {
  if (!features.externalConcerts) {
    return (
      <FeatureComingSoon title="다른 예매처 공연 준비 중" description="외부 공연 수집을 활성화한 뒤 제공됩니다." />
    );
  }

  return (
    <div className="wrap-anywhere">
      <ConcertCarousel />
      <ExternalConcerts />
    </div>
  );
}
