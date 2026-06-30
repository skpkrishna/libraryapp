"use client";

import { useAuth } from "@/lib/auth/useAuth";
import { Button } from "@/components/ui/button";
import { MobileNav } from "@/components/layout/MobileNav";
import { LogOutIcon } from "lucide-react";
import { useState } from "react";

export function Navbar() {
  const { user, logout } = useAuth();
  const [mobileNavOpen, setMobileNavOpen] = useState(false);

  return (
    <header className="sticky top-0 z-40 flex h-14 items-center border-b bg-background px-4">
      {/* Left side: mobile nav trigger + app name */}
      <div className="flex items-center gap-2">
        {user && (
          <MobileNav
            role={user.role}
            open={mobileNavOpen}
            onOpenChange={setMobileNavOpen}
          />
        )}
        <span className="text-lg font-semibold tracking-tight bg-gradient-to-r from-primary to-primary/70 bg-clip-text text-transparent">
          Library
        </span>
      </div>

      {/* Right side: user info + logout */}
      <div className="ml-auto flex items-center gap-3">
        {user && (
          <>
            <span className="hidden text-sm text-muted-foreground sm:inline-block">
              {user.role.charAt(0).toUpperCase() + user.role.slice(1)}
            </span>
            <Button
              variant="ghost"
              size="sm"
              onClick={logout}
              aria-label="Log out"
            >
              <LogOutIcon className="size-4" />
              <span className="hidden sm:inline-block">Logout</span>
            </Button>
          </>
        )}
      </div>
    </header>
  );
}
