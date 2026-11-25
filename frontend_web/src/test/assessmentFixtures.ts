import type { AssessmentResult, OwnedAttempt, SafeQuestion } from '../assessmentContracts';
export const questions: SafeQuestion[] = [
  { id: 11, topic_id: 1, prompt: 'Trace this code:\nfor n in range(2):\n    print(n)\n<img src=x onerror=alert(1)>',
    options: ['0 then 1', '1 then 2', 'Not answered', 'A long wrapped option\nwith a second line'], question_type: 'mcq', difficulty: 'easy', estimated_solving_time_seconds: 60 },
  { id: 22, topic_id: 1, prompt: 'Second synthetic question', options: ['A', 'B', 'C', 'D'], question_type: 'mcq', difficulty: 'easy', estimated_solving_time_seconds: 60 },
];
export const attempt: OwnedAttempt = { attempt_id: 8, assessment_id: 3, started_at: '2026-11-25T08:00:00Z', questions,
  status: 'in_progress', completed_at: null, learning_path_item_id: null, result_attempt_id: null };
export const result: AssessmentResult = {
  attempt_id: 8, assessment_id: 3, score: 50, total_questions: 2, answered_questions: 1, completed_at: '2026-11-25T08:10:00Z',
  answers: questions.map((q,index) => ({ question_id: q.id, prompt: q.prompt, options: q.options, selected_answer: index ? null : q.options[0],
    correct_answer: q.options[0], is_correct: !index, explanation: 'Synthetic backend explanation.' })),
  topic_performance: [{ topic_id: 1, topic_name: 'Loops', score: 50, total_questions: 2, answered_questions: 1, correct_answers: 1 }],
};
