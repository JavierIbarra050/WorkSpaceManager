import { cleanup, render, waitFor } from '@testing-library/react';
import { afterEach, beforeEach, expect, test, vi } from 'vitest';
import App from '../../src/App';
import apiClient from '../../src/services/api';
import { startSession } from '../session';

beforeEach(() => {
  localStorage.clear();
  vi.spyOn(apiClient, 'get').mockResolvedValue({ data: { success: true, data: { items: [] } } });
});

afterEach(cleanup);

test('a visitor without session is sent to the login page', async () => {
  window.history.pushState({}, '', '/bookings');

  render(<App />);

  await waitFor(() => expect(window.location.pathname).toBe('/login'));
});

test('an employee cannot open the administration pages', async () => {
  startSession(['employee']);
  window.history.pushState({}, '', '/admin/buildings');

  render(<App />);

  await waitFor(() => expect(window.location.pathname).toBe('/dashboard'));
});
