import { z } from "zod";

import {
  COMPANY_SIZE_OPTIONS,
  MAX_EXPERIENCE,
  MAX_LINKS,
  MAX_SKILLS,
} from "@/types/profile";

const DATE_PATTERN = /^\d{4}-(0[1-9]|1[0-2])$/;

function isValidHttpUrl(value: string): boolean {
  try {
    const url = new URL(value);
    return url.protocol === "http:" || url.protocol === "https:";
  } catch {
    return false;
  }
}

const requiredText = (label: string, maxLength: number) =>
  z
    .string()
    .trim()
    .min(1, `${label} is required.`)
    .max(maxLength, `${label} must be ${maxLength} characters or fewer.`);

export const personalDetailsSchema = z.object({
  first_name: z
    .string()
    .trim()
    .max(150, "First name must be 150 characters or fewer."),
  last_name: z
    .string()
    .trim()
    .max(150, "Last name must be 150 characters or fewer."),
});

export type PersonalDetailsValues = z.infer<typeof personalDetailsSchema>;

export const experienceEntrySchema = z
  .object({
    company: requiredText("Company", 120),
    title: requiredText("Title", 120),
    start_date: z
      .string()
      .trim()
      .regex(DATE_PATTERN, "Start date must use the YYYY-MM format."),
    end_date: z
      .string()
      .trim()
      .nullable()
      .refine(
        (value) => value === null || value === "" || DATE_PATTERN.test(value),
        "End date must use the YYYY-MM format."
      ),
    current: z.boolean(),
    description: z
      .string()
      .trim()
      .max(1000, "Description must be 1000 characters or fewer."),
  })
  .superRefine((entry, ctx) => {
    const endDate = entry.end_date ? entry.end_date : null;
    if (entry.current) {
      if (endDate) {
        ctx.addIssue({
          code: "custom",
          path: ["end_date"],
          message: "Current roles cannot have an end date.",
        });
      }
    } else {
      if (!endDate) {
        ctx.addIssue({
          code: "custom",
          path: ["end_date"],
          message: "Provide an end date or mark the role as current.",
        });
      } else if (endDate < entry.start_date) {
        ctx.addIssue({
          code: "custom",
          path: ["end_date"],
          message: "End date must be on or after the start date.",
        });
      }
    }
  });

export const linkSchema = z.object({
  label: requiredText("Label", 50),
  url: z
    .string()
    .trim()
    .min(1, "Link URL is required.")
    .max(500, "Link URL must be 500 characters or fewer.")
    .refine(
      (value) => /^https?:\/\//i.test(value),
      "Link URL must start with http:// or https://."
    )
    .refine(isValidHttpUrl, "Enter a valid link URL."),
});

export const candidateProfileSchema = z.object({
  headline: z
    .string()
    .trim()
    .max(160, "Headline must be 160 characters or fewer."),
  bio: z.string().trim().max(2000, "Bio must be 2000 characters or fewer."),
  skills: z
    .array(
      z
        .string()
        .trim()
        .min(1, "Skills cannot be empty.")
        .max(50, "Each skill must be 50 characters or fewer.")
    )
    .max(MAX_SKILLS, `You can add up to ${MAX_SKILLS} skills.`),
  experience: z
    .array(experienceEntrySchema)
    .max(
      MAX_EXPERIENCE,
      `You can add up to ${MAX_EXPERIENCE} experience entries.`
    ),
  links: z.array(linkSchema).max(MAX_LINKS, `You can add up to ${MAX_LINKS} links.`),
});

export type CandidateProfileValues = z.infer<typeof candidateProfileSchema>;

export const companySizeSchema = z.enum(
  COMPANY_SIZE_OPTIONS.map((option) => option.value) as [
    "",
    "1-10",
    "11-50",
    "51-200",
    "201-500",
    "501-1000",
    "1000+",
  ]
);

export const companyProfileSchema = z.object({
  name: requiredText("Company name", 200),
  website: z
    .string()
    .trim()
    .max(255, "Website must be 255 characters or fewer.")
    .refine(
      (value) =>
        value === "" ||
        (/^https?:\/\//i.test(value) && isValidHttpUrl(value)),
      "Website must be a valid http:// or https:// URL."
    ),
  industry: z
    .string()
    .trim()
    .max(100, "Industry must be 100 characters or fewer."),
  size: companySizeSchema,
  description: z
    .string()
    .trim()
    .max(2000, "Description must be 2000 characters or fewer."),
});

export type CompanyProfileValues = z.infer<typeof companyProfileSchema>;
