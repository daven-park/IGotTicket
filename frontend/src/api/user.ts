import { apiClient } from './axios';
import { User, UpdateUserRequest } from '../types/user';
import { ApiResponse } from '../types/common';

export const getMe = async (): Promise<User> => {
  const res = await apiClient.get<ApiResponse<User>>('/api/users/me');
  return res.data.data;
};

export const updateMe = async (data: UpdateUserRequest): Promise<User> => {
  const res = await apiClient.put<ApiResponse<User>>('/api/users/me', data);
  return res.data.data;
};
