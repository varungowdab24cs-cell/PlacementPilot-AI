import { render, screen } from '@testing-library/react';
import { MemoryRouter } from 'react-router-dom';
import { expect, it } from 'vitest';
import { CurriculumLesson } from '../CurriculumLesson';
import { topics } from '../assessmentContracts';

it.each([
  ['Arrays', 'Arrays'], ['Linear Search', 'Linear Search'], ['Binary Search', 'Binary Search'],
  ['Sorting Algorithms', 'Sorting Algorithms'], ['Fractions and Decimals', 'Fractions and Decimals'],
  ['Percentages', 'Percentages'], ['Ratios', 'Ratio and Proportion'], ['Profit and Loss', 'Profit and Loss'],
])('maps %s to its finalized local study guide', (topic, title) => {
  render(<MemoryRouter><CurriculumLesson topic={topic} /></MemoryRouter>);
  expect(screen.getByRole('heading', { name: `${title} study guide` })).toBeVisible();
  expect(screen.getByRole('heading', { name: 'Worked example' })).toBeVisible();
  expect(screen.getByRole('heading', { name: 'Common mistakes' })).toBeVisible();
  expect(screen.getByRole('heading', { name: 'Independent self-check (ungraded)' })).toBeVisible();
  expect(screen.getByRole('link', { name: 'Assessments' })).toHaveAttribute('href', '/assessments');
  expect(screen.queryByRole('button')).not.toBeInTheDocument();
});

it('does not map unsupported topics to another curriculum lesson', () => {
  const { container } = render(<MemoryRouter><CurriculumLesson topic="Loops" /></MemoryRouter>);
  expect(container).toBeEmptyDOMElement();
});

it('preserves unknown versus absent prerequisite data and rejects malformed IDs', () => {
  expect(topics([{ id: 1, name: 'Arrays', subject_id: 2 }])[0].prerequisite_topic_id).toBeUndefined();
  expect(topics([{ id: 1, name: 'Arrays', subject_id: 2, prerequisite_topic_id: null }])[0].prerequisite_topic_id).toBeNull();
  expect(() => topics([{ id: 1, name: 'Arrays', subject_id: 2, prerequisite_topic_id: -1 }])).toThrow();
});
