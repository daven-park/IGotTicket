import { useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { useAuthStore } from '../store/authStore';
import { login as loginApi, signup as signupApi, logout as logoutApi } from '../api/auth';
import { LoginRequest, SignupRequest } from '../types/auth';

export function useAuth() {
  const { setAuth, clearAuth, refreshToken } = useAuthStore();
  const navigate = useNavigate();
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const login = async (data: LoginRequest, redirectTo = '/') => {
    setLoading(true);
    setError(null);
    try {
      const res = await loginApi(data);
      setAuth(res.accessToken, res.refreshToken, res.user);
      navigate(redirectTo);
    } catch (err: unknown) {
      const msg =
        (err as { response?: { data?: { message?: string } } })?.response?.data?.message ||
        '로그인에 실패했습니다.';
      setError(msg);
    } finally {
      setLoading(false);
    }
  };

  const signup = async (data: SignupRequest) => {
    setLoading(true);
    setError(null);
    try {
      await signupApi(data);
      navigate('/login');
    } catch (err: unknown) {
      const msg =
        (err as { response?: { data?: { message?: string } } })?.response?.data?.message ||
        '회원가입에 실패했습니다.';
      setError(msg);
    } finally {
      setLoading(false);
    }
  };

  const logout = async () => {
    try {
      if (refreshToken) {
        await logoutApi(refreshToken);
      }
    } catch {
      // ignore
    } finally {
      clearAuth();
      navigate('/login');
    }
  };

  return { login, signup, logout, loading, error };
}
