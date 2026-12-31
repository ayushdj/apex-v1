import { addDays, today, weekday, weekName } from '../src/dates';

const at = (year: number, month: number, day: number, hour = 12) =>
  jest.useFakeTimers({ now: new Date(year, month - 1, day, hour) });

test('today is the date where the user is, early and late in the day', () => {
  at(2026, 12, 28, 0);
  expect(today()).toBe('2026-12-28');
  at(2026, 12, 28, 23);
  expect(today()).toBe('2026-12-28');
});

test('days are added across years, leap days and clock changes', () => {
  expect(addDays('2026-12-28', 7)).toBe('2027-01-04');
  expect(addDays('2028-02-28', 1)).toBe('2028-02-29');
  for (const start of ['2026-03-01', '2026-10-01']) {
    let day = start;
    for (let i = 0; i < 60; i++) day = addDays(day, 1);
    expect(day).toBe(addDays(start, 60));
  }
  expect(weekday('2027-01-03')).toBe('Sunday');
});

test.each([
  [28, 'This week', 'Next week'], // Monday
  [31, 'This week', 'Next week'],
  [34, 'This week', 'Next week'], // Sunday
  [35, 'Last week', 'This week'], // the Monday after
  [42, 'Week of Dec 28', 'Last week'],
])('weeks are named from today (December %i)', (day, first, second) => {
  at(2026, 12, day);
  expect(weekName('2026-12-28')).toBe(first);
  expect(weekName('2027-01-04')).toBe(second);
  expect(weekName('2027-01-25')).toBe('Week of Jan 25');
});
