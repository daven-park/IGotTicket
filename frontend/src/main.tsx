import { StrictMode } from 'react';
import { createRoot } from 'react-dom/client';
import { BrowserRouter, Navigate, Routes, Route } from 'react-router-dom';
import './index.css';

import Layout from './components/Layout';
import ProtectedRoute from './components/ProtectedRoute';
import AdminRoute from './components/AdminRoute';

import ConcertList from './pages/ConcertList';
import ConcertDetail from './pages/ConcertDetail';
import Login from './pages/Login';
import Signup from './pages/Signup';
import BookingRoom from './pages/BookingRoom';
import BookingList from './pages/BookingList';
import MyPage from './pages/MyPage';
import Inquiry from './pages/Inquiry';
import Admin from './pages/Admin';
import ConcertForm from './pages/ConcertForm';
import { features } from './config/features';

createRoot(document.getElementById('root')!).render(
  <StrictMode>
    <BrowserRouter>
      <Routes>
        {/* BookingRoom: no Layout (popup window) */}
        <Route path="/booking-room/:concertId" element={<BookingRoom />} />

        {/* All other routes wrapped in Layout */}
        <Route
          path="/*"
          element={
            <Layout>
              <Routes>
                <Route path="/" element={<ConcertList />} />
                <Route path="/concerts/:id" element={<ConcertDetail />} />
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
                    <Navigate to="/" replace />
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
                    <Navigate to="/" replace />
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
