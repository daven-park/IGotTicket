import { apiClient } from './axios';
import { LoginRequest, LoginResponse, SignupRequest } from '../types/auth';
import { ApiResponse } from '../types/common';
import { User } from '../types/user';

export const login = async (data: LoginRequest): Promise<LoginResponse> => {
  const res = await apiClient.post<ApiResponse<LoginResponse>>('/api/auth/login', data);
  return res.data.data;
};

export const signup = async (data: SignupRequest): Promise<User> => {
  const res = await apiClient.post<ApiResponse<User>>('/api/auth/signup', data);
  return res.data.data;
};

export const logout = async (refreshToken: string): Promise<void> => {
  await apiClient.post('/api/auth/logout', { refreshToken });
};

export const refreshToken = async (token: string): Promise<{ accessToken: string }> => {
  const res = await apiClient.post<ApiResponse<{ accessToken: string }>>('/api/auth/refresh', {
    refreshToken: token,
  });
  return res.data.data;
};
