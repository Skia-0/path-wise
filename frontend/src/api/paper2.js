import { api } from "./client";

export function fetchPaper2Meta(subject) {
  return api.get(`/paper2/meta?subject=${encodeURIComponent(subject)}`);
}

export function fetchPaper2Questions({ subject, topicId, year, limit = 5 }) {
  const params = new URLSearchParams({ subject, limit: String(limit) });
  if (topicId) params.set("topic_id", topicId);
  if (year) params.set("year", String(year));
  return api.get(`/paper2/questions?${params.toString()}`);
}

export function fetchPaper2Solution(questionId) {
  return api.get(`/paper2/solution/${encodeURIComponent(questionId)}`);
}

export function recordPaper2SelfMark(questionId, gotIt) {
  return api.post("/paper2/self-mark", { question_id: questionId, got_it: gotIt });
}

export function reportPaper2Solution(questionId) {
  return api.post("/paper2/report-solution", { question_id: questionId, got_it: false });
}
