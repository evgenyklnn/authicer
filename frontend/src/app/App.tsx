import { BrowserRouter, Navigate, Route, Routes } from "react-router-dom";
import { AppLayout } from "@/layouts/AppLayout";
import { LoginPage } from "@/modules/auth/pages/LoginPage";
import { LogoutPage } from "@/modules/auth/pages/LogoutPage";
import { OAuthCallbackPage } from "@/modules/auth/pages/OAuthCallbackPage";
import { OAuthConsentPage } from "@/modules/auth/pages/OAuthConsentPage";
import { OAuthPage } from "@/modules/auth/pages/OAuthPage";
import { OAuthSuccessPage } from "@/modules/auth/pages/OAuthSuccessPage";
import { RecoverTotpPage } from "@/modules/auth/pages/RecoverTotpPage";
import { RegisterPage } from "@/modules/auth/pages/RegisterPage";
import { VerifyOtpPage } from "@/modules/auth/pages/VerifyOtpPage";
import { BannedPage } from "@/modules/auth/pages/BannedPage";
import { TotpSetupPage } from "@/modules/account/pages/TotpSetupPage";
import { ApiDocsPage } from "@/modules/home/pages/ApiDocsPage";
import { HomePage } from "@/modules/home/pages/HomePage";
import { SettingsMenuPage } from "@/modules/user/pages/SettingsMenuPage";
import { SettingsPage } from "@/modules/user/pages/SettingsPage";
import { ApiKeysPage } from "@/modules/user/pages/ApiKeysPage";
import { DevicesPage } from "@/modules/user/pages/DevicesPage";
import { OAuthAppsPage } from "@/modules/user/pages/OAuthAppsPage";
import { UsersPage } from "@/modules/user/pages/UsersPage";
import { RequireAdmin } from "@/shared/components/RequireAdmin";
import { RouteSessionGuard } from "@/shared/components/RouteSessionGuard";

export default function App() {
  return (
    <BrowserRouter>
      <Routes>
        <Route element={<RouteSessionGuard><AppLayout /></RouteSessionGuard>}>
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
          <Route path="/app/settings" element={<SettingsMenuPage />} />
          <Route path="/app/settings/profile" element={<SettingsPage />} />
          <Route path="/api-keys" element={<Navigate to="/app/api-keys" replace />} />
          <Route path="/app/api-keys" element={<ApiKeysPage />} />
          <Route path="/app/oauth-apps" element={<OAuthAppsPage />} />
          <Route path="/app/api-docs" element={<ApiDocsPage />} />
          <Route path="/devices" element={<DevicesPage />} />
          <Route path="/idp/consent" element={<OAuthConsentPage />} />
          <Route
            path="/flvby"
            element={(
              <RequireAdmin>
                <UsersPage />
              </RequireAdmin>
            )}
          />
          <Route path="/admin/users" element={<Navigate to="/flvby" replace />} />
          <Route path="/logout" element={<LogoutPage />} />
          <Route path="*" element={<Navigate to="/" replace />} />
        </Route>
      </Routes>
    </BrowserRouter>
  );
}
