import { api } from "./client";

export function fetchAccount() {
  return api.get("/auth/profile");
}

export function deleteAccount(password) {
  return api.post("/auth/delete-account", { password });
}

export function changePassword(currentPassword, newPassword) {
  return api.post("/auth/change-password", {
    current_password: currentPassword,
    new_password: newPassword,
  });
}

export function requestPasswordReset(email) {
  return api.post("/auth/forgot-password", { email }, { auth: false });
}

export function resetPassword(accessToken, newPassword) {
  return api.post(
    "/auth/reset-password",
    { access_token: accessToken, new_password: newPassword },
    { auth: false }
  );
}
