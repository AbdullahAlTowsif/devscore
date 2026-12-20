export type UserRole = "candidate" | "recruiter" | "admin";

export interface User {
  id: string;
  email: string;
  first_name: string;
  last_name: string;
  full_name: string;
  role: UserRole;
  is_verified: boolean;
  is_demo: boolean;
  has_password: boolean;
  date_joined: string;
}

export interface AuthResponse {
  user: User;
  access: string;
  refresh: string;
}

export interface RegisterResponse {
  user: User;
  verification_required: boolean;
}

export interface SessionResponse {
  user: User;
}

export interface RefreshResponse {
  access: string;
  refresh: string;
}

export const ROLE_HOME: Record<UserRole, string> = {
  candidate: "/dashboard",
  recruiter: "/recruiter",
  admin: "/admin",
};
