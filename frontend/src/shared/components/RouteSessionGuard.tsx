import type { ReactNode } from "react";
import { useLocation } from "react-router-dom";
import { RequireAuth } from "@/shared/components/RequireAuth";

type Props = {
  children: ReactNode;
};

const PUBLIC_PATHS = new Set([
  "/login",
  "/register",
  "/oauth",
  "/oauth/callback",
  "/oauth/success",
  "/idp/consent",
  "/verify-otp",
  "/recover-totp",
  "/banned",
  "/logout",
]);

export function RouteSessionGuard({ children }: Props) {
  const { pathname } = useLocation();
  if (PUBLIC_PATHS.has(pathname)) {
    return <>{children}</>;
  }
  return <RequireAuth>{children}</RequireAuth>;
}
