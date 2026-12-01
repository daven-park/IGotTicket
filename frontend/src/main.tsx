import { StrictMode } from 'react';
import { createRoot } from 'react-dom/client';
import { BrowserRouter, Routes, Route } from 'react-router-dom';
import './index.css';

import Layout from './components/Layout';
import ProtectedRoute from './components/ProtectedRoute';
import AdminRoute from './components/AdminRoute';

import ConcertList from './pages/ConcertList';
import Practice from './pages/Practice';
import ExternalConcerts from './pages/ExternalConcerts';
import ConcertDetail from './pages/ConcertDetail';
import Login from './pages/Login';
import Signup from './pages/Signup';
import BookingRoom from './pages/BookingRoom';
import QueueWait from './pages/QueueWait';
import BookingList from './pages/BookingList';
import MyPage from './pages/MyPage';
import Inquiry from './pages/Inquiry';
import Admin from './pages/Admin';
import ConcertForm from './pages/ConcertForm';
import FeatureComingSoon from './components/FeatureComingSoon';
import { features } from './config/features';

createRoot(document.getElementById('root')!).render(
  <StrictMode>
    <BrowserRouter>
      <Routes>
        {/* QueueWait uses the full page without the shared Layout. */}
        <Route path="/queue/:concertId" element={<QueueWait />} />

        {/* All other routes wrapped in Layout */}
        <Route
          path="/*"
          element={
            <Layout>
              <Routes>
                <Route path="/" element={<ConcertList />} />
                <Route path="/practice" element={<Practice />} />
                <Route
                  path="/external-concerts"
                  element={features.externalConcerts ? (
                    <ExternalConcerts />
                  ) : (
                    <FeatureComingSoon title="다른 예매처 공연 준비 중" description="외부 공연 수집을 활성화한 뒤 제공됩니다." />
                  )}
                />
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
    </BrowserRouter>
  </StrictMode>
);
