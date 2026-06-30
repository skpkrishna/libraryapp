"use client"

import { useForm, Controller } from "react-hook-form"
import { zodResolver } from "@hookform/resolvers/zod"
import axios from "axios"
import { toast } from "sonner"

import { Button } from "@/components/ui/button"
import { Input } from "@/components/ui/input"
import { Label } from "@/components/ui/label"
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from "@/components/ui/select"
import { RouteGuard } from "@/components/auth/RouteGuard"
import { useApiClient } from "@/lib/auth/useAuth"
import { register as registerUser } from "@/lib/api/book-service"
import { registerSchema, type RegisterInput } from "@/lib/validators/auth"
import { parseApiError } from "@/lib/api/client"

export default function RegisterPage() {
  const apiClient = useApiClient()

  const {
    register,
    handleSubmit,
    setError,
    reset,
    control,
    formState: { errors, isSubmitting },
  } = useForm<RegisterInput>({
    resolver: zodResolver(registerSchema),
    defaultValues: {
      email: "",
      password: "",
      name: "",
      role: "member",
    },
  })

  const onSubmit = async (data: RegisterInput) => {
    try {
      await registerUser(apiClient, data)
      toast.success(`User ${data.name} registered as ${data.role}`)
      reset()
    } catch (error) {
      if (axios.isAxiosError(error)) {
        const status = error.response?.status

        if (status === 409) {
          toast.error("This email is already registered")
          return
        }

        if (status === 422) {
          const parsed = parseApiError(error)
          if (parsed.fieldErrors) {
            for (const fieldError of parsed.fieldErrors) {
              const fieldName = fieldError.field as keyof RegisterInput
              setError(fieldName, { message: fieldError.message })
            }
          } else {
            toast.error(parsed.message)
          }
          return
        }
      }

      const parsed = parseApiError(error)
      toast.error(parsed.message)
    }
  }

  return (
    <RouteGuard allowedRoles={["admin"]}>
      <div className="mx-auto max-w-md space-y-6">
        <h1 className="text-2xl font-bold">Register New User</h1>

        <form onSubmit={handleSubmit(onSubmit)} className="space-y-4">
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

          <div className="space-y-2">
            <Label htmlFor="password">Password</Label>
            <Input
              id="password"
              type="password"
              placeholder="Enter password"
              aria-invalid={!!errors.password}
              {...register("password")}
            />
            {errors.password && (
              <p className="text-sm text-destructive">
                {errors.password.message}
              </p>
            )}
          </div>

          <div className="space-y-2">
            <Label htmlFor="name">Name</Label>
            <Input
              id="name"
              placeholder="Enter full name"
              aria-invalid={!!errors.name}
              {...register("name")}
            />
            {errors.name && (
              <p className="text-sm text-destructive">{errors.name.message}</p>
            )}
          </div>

          <div className="space-y-2">
            <Label htmlFor="role">Role</Label>
            <Controller
              name="role"
              control={control}
              render={({ field }) => (
                <Select
                  value={field.value}
                  onValueChange={field.onChange}
                >
                  <SelectTrigger
                    id="role"
                    aria-label="Select role"
                    aria-invalid={!!errors.role}
                  >
                    <SelectValue placeholder="Select a role" />
                  </SelectTrigger>
                  <SelectContent>
                    <SelectItem value="admin">Admin</SelectItem>
                    <SelectItem value="staff">Staff</SelectItem>
                    <SelectItem value="member">Member</SelectItem>
                  </SelectContent>
                </Select>
              )}
            />
            {errors.role && (
              <p className="text-sm text-destructive">{errors.role.message}</p>
            )}
          </div>

          <Button
            type="submit"
            className="w-full"
            disabled={isSubmitting}
          >
            {isSubmitting ? "Registering..." : "Register User"}
          </Button>
        </form>
      </div>
    </RouteGuard>
  )
}
