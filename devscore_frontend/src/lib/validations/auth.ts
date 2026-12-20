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

export const emailOnlySchema = z.object({
  email: z.string().trim().min(1, "Email is required.").email("Enter a valid email."),
});

export type EmailOnlyValues = z.infer<typeof emailOnlySchema>;

export const forgotPasswordSchema = emailOnlySchema;

export type ForgotPasswordValues = z.infer<typeof forgotPasswordSchema>;

export const resetPasswordSchema = z
  .object({
    password: passwordSchema,
    password_confirm: z.string().min(1, "Confirm your new password."),
  })
  .refine((values) => values.password === values.password_confirm, {
    path: ["password_confirm"],
    message: "Passwords do not match.",
  });

export type ResetPasswordValues = z.infer<typeof resetPasswordSchema>;

export const changePasswordSchema = z
  .object({
    current_password: z.string().min(1, "Enter your current password."),
    new_password: passwordSchema,
    new_password_confirm: z.string().min(1, "Confirm your new password."),
  })
  .refine((values) => values.new_password === values.new_password_confirm, {
    path: ["new_password_confirm"],
    message: "Passwords do not match.",
  });

export type ChangePasswordValues = z.infer<typeof changePasswordSchema>;
