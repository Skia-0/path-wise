import { api } from "./client";

export function fetchAccount() {
  return api.get("/auth/profile");
}

export function deleteAccount(password) {
  return api.post("/auth/delete-account", { password });
}
