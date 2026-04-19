import type { ReactNode } from "react";
import { Navigate, useLocation } from "react-router-dom";
import { getAccessToken } from "@/shared/session";

type Props = { children: ReactNode };

/** Redirects to /login when there is no access token (sessionStorage). */
export function RequireAuth({ children }: Props) {
  const token = getAccessToken();
  const location = useLocation();

  if (!token) {
    return <Navigate to="/login" state={{ from: location.pathname }} replace />;
  }

  return <>{children}</>;
}
