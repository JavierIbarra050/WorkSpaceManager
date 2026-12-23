import { beforeEach, expect, test } from 'vitest';
import authService from '../../src/services/authService';
import { startSession } from '../session';

beforeEach(() => localStorage.clear());

test('without a token there is no session', () => {
  expect(authService.isAuthenticated()).toBe(false);
});

test('an expired token is not a valid session', () => {
  startSession(['admin'], -60);

  expect(authService.isAuthenticated()).toBe(false);
});

test('roles are read from the token', () => {
  startSession(['employee']);

  expect(authService.isAuthenticated()).toBe(true);
  expect(authService.hasRole('employee')).toBe(true);
  expect(authService.hasRole('admin')).toBe(false);
});

test('logout ends the session', () => {
  startSession(['employee']);

  authService.logout();

  expect(authService.isAuthenticated()).toBe(false);
});
