const dev = location.port === '4200';
const host = location.hostname === 'localhost' ? '127.0.0.1' : location.hostname;

export const API_URL = dev ? `http://${host}:8000` : '/api';
export const GOOGLE_CLIENT_ID =
  '712585407109-6bq0q7k404vmda66pbbg5uj19uuprqgm.apps.googleusercontent.com';