export const PASSWORD_LIMITS = { min: 8, max: 100 } as const;

export function passwordValidationError(password: string): string | null {
  if (password.length < PASSWORD_LIMITS.min || password.length > PASSWORD_LIMITS.max) {
    return '비밀번호는 8자 이상 100자 이하여야 합니다.';
  }
  return null;
}
