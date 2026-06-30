import { z } from "zod";

export const bookCreateSchema = z.object({
  title: z.string().min(1, "Title is required").max(500, "Title too long"),
  author: z.string().min(1, "Author is required").max(200, "Author name too long"),
  isbn: z.string().length(13, "ISBN must be 13 digits").regex(/^\d+$/, "ISBN must contain only digits"),
  total_quantity: z.number().int().min(1, "Minimum 1").max(10000, "Maximum 10,000"),
});

export type BookCreateInput = z.infer<typeof bookCreateSchema>;
