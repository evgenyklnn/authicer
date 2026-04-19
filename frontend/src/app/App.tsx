import { BrowserRouter, Navigate, Route, Routes } from "react-router-dom";
import { AppLayout } from "@/layouts/AppLayout";
import { HomePage } from "@/modules/home/pages/HomePage";
import { LoginPage } from "@/modules/auth/pages/LoginPage";
import { LogoutPage } from "@/modules/auth/pages/LogoutPage";
import { OAuthCallbackPage } from "@/modules/auth/pages/OAuthCallbackPage";
import { OAuthPage } from "@/modules/auth/pages/OAuthPage";
import { OAuthSuccessPage } from "@/modules/auth/pages/OAuthSuccessPage";
import { RecoverTotpPage } from "@/modules/auth/pages/RecoverTotpPage";
import { RegisterPage } from "@/modules/auth/pages/RegisterPage";
import { VerifyOtpPage } from "@/modules/auth/pages/VerifyOtpPage";
import { TotpSetupPage } from "@/modules/account/pages/TotpSetupPage";
import { RequireAuth } from "@/shared/components/RequireAuth";
import { SettingsPage } from "@/modules/user/pages/SettingsPage";

export default function App() {
  return (
    <BrowserRouter>
      <Routes>
        <Route element={<AppLayout />}>
          <Route path="/" element={<HomePage />} />
          <Route path="/register" element={<RegisterPage />} />
          <Route path="/login" element={<LoginPage />} />
          <Route path="/oauth" element={<OAuthPage />} />
          <Route path="/oauth/callback" element={<OAuthCallbackPage />} />
          <Route path="/oauth/success" element={<OAuthSuccessPage />} />
          <Route path="/verify-otp" element={<VerifyOtpPage />} />
          <Route path="/recover-totp" element={<RecoverTotpPage />} />
          <Route path="/totp-setup" element={<TotpSetupPage />} />
          <Route
            path="/app/settings"
            element={
              <RequireAuth>
                <SettingsPage />
              </RequireAuth>
            }
          />
          <Route path="/logout" element={<LogoutPage />} />
          <Route path="*" element={<Navigate to="/" replace />} />
        </Route>
      </Routes>
    </BrowserRouter>
  );
}
