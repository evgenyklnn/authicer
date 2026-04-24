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
import { BannedPage } from "@/modules/auth/pages/BannedPage";
import { TotpSetupPage } from "@/modules/account/pages/TotpSetupPage";
import { RequireAuth } from "@/shared/components/RequireAuth";
import { SettingsMenuPage } from "@/modules/user/pages/SettingsMenuPage";
import { SettingsPage } from "@/modules/user/pages/SettingsPage";
import { ApiKeysPage } from "@/modules/user/pages/ApiKeysPage";
import { DevicesPage } from "@/modules/user/pages/DevicesPage";
import { UsersPage } from "@/modules/user/pages/UsersPage";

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
          <Route path="/banned" element={<BannedPage />} />
          <Route path="/totp-setup" element={<TotpSetupPage />} />
          <Route
            path="/app/settings"
            element={
              <RequireAuth>
                <SettingsMenuPage />
              </RequireAuth>
            }
          />
          <Route
            path="/app/settings/profile"
            element={
              <RequireAuth>
                <SettingsPage />
              </RequireAuth>
            }
          />
          <Route
            path="/api-keys"
            element={
              <RequireAuth>
                <ApiKeysPage />
              </RequireAuth>
            }
          />
          <Route
            path="/devices"
            element={
              <RequireAuth>
                <DevicesPage />
              </RequireAuth>
            }
          />
          <Route
            path="/admin/users"
            element={
              <RequireAuth>
                <UsersPage />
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
