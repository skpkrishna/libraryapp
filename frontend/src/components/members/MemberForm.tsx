"use client"

import { useForm } from "react-hook-form"
import { zodResolver } from "@hookform/resolvers/zod"
import axios from "axios"
import { toast } from "sonner"

import { Button } from "@/components/ui/button"
import { Input } from "@/components/ui/input"
import { Label } from "@/components/ui/label"
import { useCreateMember } from "@/lib/hooks/useMembers"
import { memberCreateSchema, type MemberCreateInput } from "@/lib/validators/member"
import { parseApiError } from "@/lib/api/client"

interface MemberFormProps {
  onSuccess?: () => void
  onCancel?: () => void
}

export function MemberForm({ onSuccess, onCancel }: MemberFormProps) {
  const createMember = useCreateMember()

  const {
    register,
    handleSubmit,
    setError,
    formState: { errors, isSubmitting },
  } = useForm<MemberCreateInput>({
    resolver: zodResolver(memberCreateSchema),
    defaultValues: {
      name: "",
      email: "",
    },
  })

  const onSubmit = async (data: MemberCreateInput) => {
    try {
      await createMember.mutateAsync(data)
      onSuccess?.()
    } catch (error) {
      if (axios.isAxiosError(error) && error.response?.status === 422) {
        const parsed = parseApiError(error)
        if (parsed.fieldErrors) {
          for (const fieldError of parsed.fieldErrors) {
            const fieldName = fieldError.field as keyof MemberCreateInput
            setError(fieldName, { message: fieldError.message })
          }
        } else {
          toast.error(parsed.message)
        }
        return
      }

      const parsed = parseApiError(error)
      toast.error(parsed.message)
    }
  }

  const isPending = createMember.isPending

  return (
    <form onSubmit={handleSubmit(onSubmit)} className="space-y-4">
      <div className="space-y-2">
        <Label htmlFor="name">Name</Label>
        <Input
          id="name"
          placeholder="Enter member name"
          aria-invalid={!!errors.name}
          {...register("name")}
        />
        {errors.name && (
          <p className="text-sm text-destructive">{errors.name.message}</p>
        )}
      </div>

      <div className="space-y-2">
        <Label htmlFor="email">Email</Label>
        <Input
          id="email"
          type="email"
          placeholder="Enter email address"
          aria-invalid={!!errors.email}
          {...register("email")}
        />
        {errors.email && (
          <p className="text-sm text-destructive">{errors.email.message}</p>
        )}
      </div>

      <div className="flex justify-end gap-2 pt-2">
        {onCancel && (
          <Button type="button" variant="outline" onClick={onCancel}>
            Cancel
          </Button>
        )}
        <Button type="submit" disabled={isPending || isSubmitting}>
          {isPending ? "Creating..." : "Create Member"}
        </Button>
      </div>
    </form>
  )
}
