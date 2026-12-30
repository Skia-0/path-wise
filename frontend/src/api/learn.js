import { api, downloadFile } from "./client";

export function fetchProgress(subject) {
  return api.get(`/learn/progress?subject=${encodeURIComponent(subject)}`);
}

export function searchQuestions(subject, text) {
  const params = new URLSearchParams({ subject, q: text });
  return api.get(`/learn/search?${params.toString()}`);
}

export function fetchBookmarks() {
  return api.get("/learn/bookmarks");
}

export function fetchBookmarkIds() {
  return api.get("/learn/bookmarks/ids");
}

export function setBookmark(questionId, saved) {
  return api.post("/learn/bookmarks", { question_id: questionId, saved });
}

export function reportQuestion({ questionId, reason, note }) {
  return api.post("/learn/report", { question_id: questionId, reason, note });
}

export function downloadResearchData() {
  return downloadFile("/research/export", "pathwise-data.zip");
}
