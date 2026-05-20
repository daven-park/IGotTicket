export type InquiryStatus = 'PENDING' | 'ANSWERED';

export interface CreateInquiryRequest {
  title: string;
  content: string;
}

export interface Inquiry {
  id: number;
  title: string;
  content: string;
  status: InquiryStatus;
  createdAt: string;
  answer?: string;
}
