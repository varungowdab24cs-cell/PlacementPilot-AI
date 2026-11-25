import type { Mastery, Profile } from '../contracts';

// Synthetic fixtures are test-only. Runtime has no mock-data path.
export const student: Profile = {
  id: 1, full_name: 'Synthetic Student', email: 'student@example.com', department: 'CSE', semester: 5,
  programming_language_preference: 'Python', target_company_categories: ['product'], preparation_goals: 'Practice arrays',
  created_at: '2026-11-25T08:00:00Z', updated_at: '2026-11-25T08:00:00Z',
};
export const emptyMetrics: Mastery = {
  observed_accuracy: null, correct_answers: 0, assessed_questions: 0, completed_attempts: 0,
  assessed_topics: 0, available_topics: 6, completed_mcq_activities: 0, overall_score: null, classified_topics: 0, topics: [],
};
export const evidenceMetrics: Mastery = {
  ...emptyMetrics, observed_accuracy: 75, correct_answers: 6, assessed_questions: 8, completed_attempts: 2,
  assessed_topics: 1, classified_topics: 1, completed_mcq_activities: 1, overall_score: 81.25,
  topics: [{ topic_id: 3, topic_name: 'Loops', mastery_score: 81.25, mastery_level: 'Strong', assessment_count: 2, is_sufficient: true }],
};
export const json = (body: unknown, status = 200) => new Response(JSON.stringify(body), { status, headers: { 'Content-Type': 'application/json' } });
