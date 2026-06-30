import { z } from "zod";

export const memberCreateSchema = z.object({
  name: z.string().min(1, "Name is required").max(100, "Name too long"),
  email: z.string().email("Invalid email address"),
});

export type MemberCreateInput = z.infer<typeof memberCreateSchema>;
