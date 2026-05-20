import { apiClient } from './axios';
import { Inquiry, CreateInquiryRequest } from '../types/inquiry';
import { ApiResponse } from '../types/common';

export const createInquiry = async (data: CreateInquiryRequest): Promise<Inquiry> => {
  const res = await apiClient.post<ApiResponse<Inquiry>>('/api/inquiries', data);
  return res.data.data;
};

export const getMyInquiries = async (): Promise<Inquiry[]> => {
  const res = await apiClient.get<ApiResponse<Inquiry[]>>('/api/inquiries/me');
  return res.data.data;
};
