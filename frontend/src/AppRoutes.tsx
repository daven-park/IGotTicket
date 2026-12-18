import { Navigate, Routes, Route } from 'react-router-dom';
import Layout from './components/Layout';
import ProtectedRoute from './components/ProtectedRoute';
import AdminRoute from './components/AdminRoute';

import CaptchaPractice from './pages/CaptchaPractice';
import PracticeHome from './pages/PracticeHome';
import Practice from './pages/Practice';
import QuickClick from './pages/QuickClick';
import RealLobby from './pages/RealLobby';
import RealDetail from './pages/RealDetail';
import RealQueue from './pages/RealQueue';
import RealBooking from './pages/RealBooking';
import RealResult from './pages/RealResult';
import Concerts from './pages/Concerts';
import ConcertDetail from './pages/ConcertDetail';
import Login from './pages/Login';
import Signup from './pages/Signup';
import BookingRoom from './pages/BookingRoom';
import QueueWait from './pages/QueueWait';
import BookingList from './pages/BookingList';
import MyPage from './pages/MyPage';
import Pet from './pages/Pet';
import { PetSession } from './features/pet/PetSession';
import Inquiry from './pages/Inquiry';
import Admin from './pages/Admin';
import ConcertForm from './pages/ConcertForm';
import FeatureComingSoon from './components/FeatureComingSoon';
import { features } from './config/features';

export function AppRoutes() {
  return <PetSession><AppRouteTree /></PetSession>;
}

function AppRouteTree() {
  return (
    <Routes>
      <Route path="/practice/captcha" element={<CaptchaPractice />} />
      <Route path="/queue/:concertId" element={<QueueWait />} />

      <Route path="/real/:roomId/queue" element={<ProtectedRoute><RealQueue /></ProtectedRoute>} />
      <Route path="/real/:roomId/booking" element={<ProtectedRoute><RealBooking /></ProtectedRoute>} />
      <Route path="/real/:roomId/result" element={<ProtectedRoute><RealResult /></ProtectedRoute>} />

      {/* All other routes wrapped in Layout */}
      <Route
        path="/*"
        element={
          <Layout>
            <Routes>
              <Route path="/" element={<PracticeHome />} />
              <Route path="/practice" element={<Practice />} />
              <Route path="/practice/quick-click" element={<QuickClick />} />
              <Route path="/real" element={<ProtectedRoute><RealLobby /></ProtectedRoute>} />
              <Route path="/real/:roomId" element={<ProtectedRoute><RealDetail /></ProtectedRoute>} />
              <Route
                path="/concerts"
                element={
                  <ProtectedRoute>
                    <Concerts />
                  </ProtectedRoute>
                }
              />
              <Route path="/external-concerts" element={<Navigate to="/concerts" replace />} />
              <Route path="/concerts/:id" element={<ConcertDetail />} />
              <Route
                path="/booking-room/:concertId"
                element={
                  <ProtectedRoute>
                    <BookingRoom />
                  </ProtectedRoute>
                }
              />
              <Route path="/login" element={<Login />} />
              <Route path="/signup" element={<Signup />} />
              <Route
                path="/bookings"
                element={
                  <ProtectedRoute>
                    <BookingList />
                  </ProtectedRoute>
                }
              />
              <Route
                path="/mypage"
                element={
                  <ProtectedRoute>
                    <MyPage />
                  </ProtectedRoute>
                }
              />
              <Route path="/pet" element={<ProtectedRoute><Pet /></ProtectedRoute>} />
              <Route
                path="/inquiry"
                element={features.inquiry ? (
                  <ProtectedRoute>
                    <Inquiry />
                  </ProtectedRoute>
                ) : (
                  <FeatureComingSoon title="문의 기능 준비 중" description="문의 등록·조회 API 구현 후 제공됩니다." />
                )}
              />
              <Route
                path="/admin"
                element={features.adminDashboard ? (
                  <ProtectedRoute>
                    <AdminRoute>
                      <Admin />
                    </AdminRoute>
                  </ProtectedRoute>
                ) : (
                  <FeatureComingSoon title="관리자 대기열 기능 준비 중" description="운영용 Queue 통계·설정 API 구현 후 제공됩니다." />
                )}
              />
              <Route
                path="/admin/concerts/new"
                element={
                  <ProtectedRoute>
                    <AdminRoute>
                      <ConcertForm />
                    </AdminRoute>
                  </ProtectedRoute>
                }
              />
              <Route
                path="/admin/concerts/:id/edit"
                element={
                  <ProtectedRoute>
                    <AdminRoute>
                      <ConcertForm />
                    </AdminRoute>
                  </ProtectedRoute>
                }
              />
            </Routes>
          </Layout>
        }
      />
    </Routes>
  );
}
