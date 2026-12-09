import { Link } from 'react-router-dom';
import units from './curriculum_learning_units.json';

type Exercise = { prompt: string; answer: string };

function ExerciseDetails({ label, exercise }: { label: string; exercise: Exercise }) {
  return <section>
    <h4>{label}</h4>
    <p>{exercise.prompt}</p>
    <details><summary>Show solution</summary><p>{exercise.answer}</p></details>
  </section>;
}

export function CurriculumLesson({ topic }: { topic: string }) {
  if (!Object.hasOwn(units, topic)) return null;
  const unit = units[topic as keyof typeof units];
  return <section>
    <h3>{unit.title} study guide</h3>
    <p className="help-text">These lesson exercises are ungraded self-checks. Revealing a solution does not submit answers, complete path practice, or update estimated mastery.</p>
    <p>{unit.concept}</p>
    <h4>Worked example</h4>
    <p>{unit.example}</p>
    <h4>Common mistakes</h4>
    <ul>{unit.mistakes.map(mistake => <li key={mistake}>{mistake}</li>)}</ul>
    <ExerciseDetails label="Guided practice (ungraded)" exercise={unit.practice} />
    <ExerciseDetails label="Independent self-check (ungraded)" exercise={unit.reassessment} />
    <p>Next: use this activity’s Start practice or Resume practice action for scored MCQs, or Review result if it is complete. After practice, open <Link to="/assessments">Assessments</Link> and choose Curriculum reassessment for the separate scored form.</p>
  </section>;
}
