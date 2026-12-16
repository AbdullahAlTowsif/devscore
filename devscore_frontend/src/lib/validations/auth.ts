import { z } from "zod";

export const loginSchema = z.object({
  email: z.string().trim().min(1, "Email is required.").email("Enter a valid email."),
  password: z.string().min(1, "Password is required."),
});

export type LoginValues = z.infer<typeof loginSchema>;

const passwordSchema = z
  .string()
  .min(8, "Password must be at least 8 characters.")
  .refine((value) => !/^\d+$/.test(value), "Password cannot be entirely numeric.");

export const registerSchema = z
  .object({
    first_name: z.string().trim().max(150),
    last_name: z.string().trim().max(150),
    email: z.string().trim().min(1, "Email is required.").email("Enter a valid email."),
    role: z.enum(["candidate", "recruiter"], {
      message: "Choose candidate or recruiter.",
    }),
    password: passwordSchema,
    password_confirm: z.string().min(1, "Confirm your password."),
  })
  .refine((values) => values.password === values.password_confirm, {
    path: ["password_confirm"],
    message: "Passwords do not match.",
  });

export type RegisterValues = z.infer<typeof registerSchema>;
