const encode = (value: object) => Buffer.from(JSON.stringify(value)).toString('base64url');

export function startSession(roles: string[], expiresInSeconds = 3600): void {
  const exp = Math.floor(Date.now() / 1000) + expiresInSeconds;
  const token = `${encode({ alg: 'none' })}.${encode({ sub: 'u-1', roles, exp })}.`;
  localStorage.setItem('access_token', token);
}
