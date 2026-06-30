"use client";

import { useAuth } from "@/lib/auth/useAuth";
import { MemberDashboard } from "@/components/dashboard/MemberDashboard";
import { StaffDashboard } from "@/components/dashboard/StaffDashboard";

export default function DashboardPage() {
  const { user } = useAuth();
  const role = user?.role;

  return (
    <div className="space-y-6">
      <h1 className="text-2xl font-bold">Dashboard</h1>

      {role === "member" && <MemberDashboard />}
      {(role === "staff" || role === "admin") && <StaffDashboard />}
    </div>
  );
}
