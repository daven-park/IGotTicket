import { useEffect, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { useAuthStore } from '../store/authStore';
import { login as loginApi, signup as signupApi, logout as logoutApi } from '../api/auth';
import { LoginRequest, SignupRequest } from '../types/auth';
import { authErrorMessage, loginRetryAfterSeconds } from '../features/auth/feedback';

export function useAuth() {
  const { setAuth, clearAuth, refreshToken } = useAuthStore();
  const navigate = useNavigate();
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [retryAfterSeconds, setRetryAfterSeconds] = useState(0);

  useEffect(() => {
    if (retryAfterSeconds <= 0) {
      return;
    }

    const timer = window.setTimeout(() => {
      setRetryAfterSeconds((remaining) => Math.max(0, remaining - 1));
    }, 1000);

    return () => window.clearTimeout(timer);
  }, [retryAfterSeconds]);

  const login = async (data: LoginRequest, redirectTo = '/') => {
    // 서버가 login overload를 429로 응답한 동안에는 같은 자격 증명을 즉시 재전송하지 않는다.
    if (retryAfterSeconds > 0) {
      return;
    }

    setLoading(true);
    setError(null);
    try {
      const res = await loginApi(data);
      setAuth(res.accessToken, res.refreshToken, res.user);
      navigate(redirectTo);
    } catch (err: unknown) {
      const retryAfter = loginRetryAfterSeconds(err);
      if (retryAfter !== null) {
        setRetryAfterSeconds(retryAfter);
        setError(`${retryAfter}초 후 다시 로그인할 수 있습니다.`);
        return;
      }

      const msg = authErrorMessage(err, '로그인에 실패했습니다.');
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
      const msg = authErrorMessage(err, '회원가입에 실패했습니다.');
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

  return { login, signup, logout, loading, error, retryAfterSeconds };
}
