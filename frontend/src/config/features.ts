const enabled = (value: string | undefined) => value === 'true';

export const features = {
  inquiry: enabled(import.meta.env.VITE_ENABLE_INQUIRY),
  adminDashboard: enabled(import.meta.env.VITE_ENABLE_ADMIN_DASHBOARD),
  externalConcerts: enabled(import.meta.env.VITE_ENABLE_EXTERNAL_CONCERTS),
};

