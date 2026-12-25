export type UploadPurpose =
  | "candidate_avatar"
  | "candidate_resume"
  | "company_logo"
  | "problem_image";

export interface AssetUrl {
  url: string;
}

export interface ResumeAsset {
  url: string;
  filename: string;
  bytes: number;
  uploaded_at: string;
  expires_at: string;
}

export interface CandidateExperience {
  company: string;
  title: string;
  start_date: string;
  end_date: string | null;
  current: boolean;
  description: string;
}

export interface CandidateLink {
  label: string;
  url: string;
}

export interface CandidateProfile {
  headline: string;
  bio: string;
  skills: string[];
  experience: CandidateExperience[];
  links: CandidateLink[];
  avatar: AssetUrl | null;
  resume: ResumeAsset | null;
  updated_at: string;
}

export const COMPANY_SIZE_OPTIONS = [
  { value: "", label: "Select company size" },
  { value: "1-10", label: "1-10 employees" },
  { value: "11-50", label: "11-50 employees" },
  { value: "51-200", label: "51-200 employees" },
  { value: "201-500", label: "201-500 employees" },
  { value: "501-1000", label: "501-1000 employees" },
  { value: "1000+", label: "1000+ employees" },
] as const;

export type CompanySize = (typeof COMPANY_SIZE_OPTIONS)[number]["value"];

export interface CompanyProfile {
  id: string;
  name: string;
  logo: AssetUrl | null;
  website: string;
  industry: string;
  size: CompanySize | "";
  description: string;
  credit_balance: number;
  status: "active" | "suspended";
  updated_at: string;
}

export interface UploadSignature {
  upload_id: string;
  upload_url: string;
  fields: Record<string, string>;
  expires_at: string;
}

export const MAX_IMAGE_BYTES = 2 * 1024 * 1024;
export const MAX_PDF_BYTES = 5 * 1024 * 1024;
export const MAX_SKILLS = 30;
export const MAX_EXPERIENCE = 20;
export const MAX_LINKS = 10;
